const form = document.getElementById('uploadForm');
const previewEl = document.getElementById('preview');
const statusEl = document.getElementById('status');
const summaryEl = document.getElementById('summary');

form.addEventListener('submit', async (e) => {
  e.preventDefault();
  if (statusEl.classList.contains('hidden')) statusEl.classList.remove('hidden');
  statusEl.textContent = 'Uploading and extracting text...';
  summaryEl.textContent = '';

  const fileInput = document.getElementById('fileInput');
  if (!fileInput.files.length) {
    statusEl.textContent = 'Please choose a file.';
    return;
  }

  const formData = new FormData();
  formData.append('file', fileInput.files[0]);
  const checked = document.querySelector('input[name="length"]:checked');
  const length = checked ? checked.value : 'Medium';
  formData.append('length', length);

  try {
    const resp = await fetch('/summarize/', {
      method: 'POST',
      body: formData,
    });

    const data = await resp.json();
    if (!resp.ok) {
      statusEl.textContent = data.error || 'Something went wrong';
      if (data.detail) console.error(data.detail);
      return;
    }

    statusEl.textContent = 'Summary generated successfully.';

    // Show placeholder preview (server doesn't return extracted text)
    previewEl.textContent = 'Preview not included in this build. Use server logs to inspect extracted text.';
    summaryEl.textContent = data.summary;
  } catch (err) {
    console.error(err);
    statusEl.textContent = 'Network or server error';
  }
});
