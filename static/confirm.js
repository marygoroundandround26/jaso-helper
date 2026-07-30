function confirmDelete(button, confirmText) {
  if (button.dataset.confirming === "1") {
    button.form.submit();
    return;
  }
  button.dataset.confirming = "1";
  button.dataset.originalText = button.textContent;
  button.textContent = confirmText;
  button.style.background = "#c0392b";
  button.style.color = "white";
  button.style.borderColor = "#c0392b";
  button.dataset.resetTimer = setTimeout(function () {
    button.dataset.confirming = "";
    button.textContent = button.dataset.originalText;
    button.style.background = "";
    button.style.color = "";
    button.style.borderColor = "";
  }, 3000);
}
