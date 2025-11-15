import os
import json
import requests
from django.shortcuts import render
from django.http import JsonResponse
from django.conf import settings
from django.views.decorators.csrf import csrf_exempt
from django.utils.crypto import get_random_string

import pdfplumber
from PIL import Image
import pytesseract

# Globals for lazy summarizer
_SUMMARIZER = None
_SUMMARIZER_FRAMEWORK = None  # 'torch' or 'tf' or None

ALLOWED_EXT = {'pdf', 'png', 'jpg', 'jpeg'}
HF_API_ENV = 'HF_API_TOKEN'  # environment variable name for Hugging Face Inference API token
DEFAULT_HF_MODEL = 'sshleifer/distilbart-cnn-12-6'


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXT


def extract_text_from_file(path, ext):
    text = ''
    ext = ext.lower()
    if ext == 'pdf':
        with pdfplumber.open(path) as pdf:
            for page in pdf.pages:
                text += page.extract_text() or ''
    else:
        img = Image.open(path)
        text = pytesseract.image_to_string(img)
    return text


def _init_local_summarizer(model_name=DEFAULT_HF_MODEL):
    """
    Attempt to initialize a local transformers pipeline. Returns True if successful.
    This function imports torch/tensorflow and transformers only when needed.
    """
    global _SUMMARIZER, _SUMMARIZER_FRAMEWORK
    if _SUMMARIZER is not None:
        return True

    # Try PyTorch
    try:
        import torch  # noqa: F401
        from transformers import pipeline
        _SUMMARIZER = pipeline('summarization', model=model_name)
        _SUMMARIZER_FRAMEWORK = 'torch'
        return True
    except Exception:
        # Try TensorFlow
        try:
            import tensorflow as tf  # noqa: F401
            from transformers import pipeline
            _SUMMARIZER = pipeline('summarization', model=model_name, framework='tf')
            _SUMMARIZER_FRAMEWORK = 'tf'
            return True
        except Exception:
            _SUMMARIZER = None
            _SUMMARIZER_FRAMEWORK = None
            return False


def _hf_inference_api_summarize(text, model_name, max_length, min_length, hf_token):
    """
    Call Hugging Face Inference API to summarize text. Requires HF token.
    """
    assert hf_token, "HF token required for remote inference"
    url = f"https://api-inference.huggingface.co/models/{model_name}"
    headers = {"Authorization": f"Bearer {hf_token}", "Accept": "application/json"}
    payload = {"inputs": text, "parameters": {"max_length": max_length, "min_length": min_length}}
    resp = requests.post(url, headers=headers, json=payload, timeout=60)
    if resp.status_code != 200:
        raise RuntimeError(f"HF inference API error {resp.status_code}: {resp.text}")
    data = resp.json()
    # API returns a list of dicts with 'summary_text' or a string; handle both
    if isinstance(data, list) and isinstance(data[0], dict) and 'summary_text' in data[0]:
        return ' '.join(item['summary_text'] for item in data if 'summary_text' in item)
    if isinstance(data, dict) and 'summary_text' in data:
        return data['summary_text']
    if isinstance(data, str):
        return data
    raise RuntimeError(f"Unexpected HF response: {data}")


def index(request):
    return render(request, 'summarizer/index.html')


@csrf_exempt
def summarize(request):
    if request.method != 'POST':
        return JsonResponse({'error': 'Only POST allowed'}, status=405)

    if 'file' not in request.FILES:
        return JsonResponse({'error': 'No file part'}, status=400)

    file = request.FILES['file']
    if file.name == '':
        return JsonResponse({'error': 'No selected file'}, status=400)

    if not allowed_file(file.name):
        return JsonResponse({'error': 'Unsupported file type'}, status=400)

    length_choice = request.POST.get('length', 'Medium')
    max_length = {'Short': 60, 'Medium': 120, 'Long': 180}.get(length_choice, 120)
    min_length = max_length // 3

    suf = get_random_string(8)
    fname = f"{suf}_{file.name}"
    save_path = os.path.join(settings.MEDIA_ROOT, fname)
    os.makedirs(settings.MEDIA_ROOT, exist_ok=True)

    with open(save_path, 'wb') as f:
        for chunk in file.chunks():
            f.write(chunk)

    try:
        ext = file.name.rsplit('.', 1)[1]
        text = extract_text_from_file(save_path, ext)
    except Exception as e:
        try:
            os.remove(save_path)
        except Exception:
            pass
        return JsonResponse({'error': 'Failed to extract text', 'detail': str(e)}, status=500)

    if not text.strip():
        try:
            os.remove(save_path)
        except Exception:
            pass
        return JsonResponse({'error': 'No readable text found in the uploaded file.'}, status=400)

    # Ensure local summarizer is initialized (lazy)
    if _SUMMARIZER is None:
        _init_local_summarizer(DEFAULT_HF_MODEL)

    summary = None
    try:
        if _SUMMARIZER is not None:
            # Local summarization
            chunk_size = 1000
            parts = [text[i:i + chunk_size] for i in range(0, len(text), chunk_size)]
            out_parts = []
            for part in parts:
                res = _SUMMARIZER(part, max_length=max_length, min_length=min_length, do_sample=False)
                out_parts.append(res[0]['summary_text'])
            summary = ' '.join(out_parts)
        else:
            # No local framework found. Try HF Inference API if token provided.
            hf_token = os.environ.get(HF_API_ENV) or os.environ.get('HF_TOKEN')
            if not hf_token:
                raise RuntimeError(
                    'No local deep learning framework found (torch/tf). Install PyTorch or set HF_API_TOKEN environment variable to use Hugging Face Inference API.'
                )

            chunk_size = 1000
            parts = [text[i:i + chunk_size] for i in range(0, len(text), chunk_size)]
            out_parts = []
            for part in parts:
                s = _hf_inference_api_summarize(part, DEFAULT_HF_MODEL, max_length, min_length, hf_token)
                out_parts.append(s)
            summary = ' '.join(out_parts)
    except Exception as e:
        try:
            os.remove(save_path)
        except Exception:
            pass
        return JsonResponse({'error': 'Summarization failed', 'detail': str(e)}, status=500)

    try:
        os.remove(save_path)
    except Exception:
        pass

    return JsonResponse({'summary': summary})
