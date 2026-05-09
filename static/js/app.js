const form = document.querySelector("[data-converter-form]");
const fileInput = document.querySelector("[data-file-input]");
const fileName = document.querySelector("[data-file-name]");
const dropzone = document.querySelector("[data-dropzone]");
const submitButton = document.querySelector("[data-submit-button]");
const confirmForms = document.querySelectorAll("[data-confirm-message]");

function updateFileName(file) {
  if (!fileName) return;
  fileName.textContent = file ? file.name : "Arraste ou escolha um arquivo";
}

if (fileInput) {
  fileInput.addEventListener("change", () => {
    updateFileName(fileInput.files[0]);
  });
}

if (dropzone && fileInput) {
  ["dragenter", "dragover"].forEach((eventName) => {
    dropzone.addEventListener(eventName, (event) => {
      event.preventDefault();
      dropzone.classList.add("is-dragging");
    });
  });

  ["dragleave", "drop"].forEach((eventName) => {
    dropzone.addEventListener(eventName, (event) => {
      event.preventDefault();
      dropzone.classList.remove("is-dragging");
    });
  });

  dropzone.addEventListener("drop", (event) => {
    const file = event.dataTransfer.files[0];
    if (!file) return;
    fileInput.files = event.dataTransfer.files;
    updateFileName(file);
  });
}

if (form && submitButton) {
  form.addEventListener("submit", () => {
    submitButton.classList.add("is-loading");
    submitButton.querySelector("span").textContent = "Convertendo...";
  });
}

confirmForms.forEach((confirmForm) => {
  confirmForm.addEventListener("submit", (event) => {
    const message = confirmForm.dataset.confirmMessage || "Deseja continuar?";
    if (!window.confirm(message)) {
      event.preventDefault();
    }
  });
});
