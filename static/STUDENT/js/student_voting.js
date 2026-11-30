document.addEventListener("DOMContentLoaded", function () {

    const forms = document.querySelectorAll(".ballot-form");
    const modal = document.getElementById("confirmModal");
    const list = document.getElementById("confirmList");
    const errorLine = document.getElementById("confirmError");
    const cancelButton = document.getElementById("confirmCancel");
    const submitButton = document.getElementById("confirmSubmit");

    let pendingForm = null;

    function selected(form) {
        return Array.from(form.querySelectorAll('input[type="radio"]:checked'));
    }

    // Update "x of y positions selected" and the Submit button
    function refresh(form) {
        const countEl = form.querySelector(".pick-count");
        const submit = form.querySelector(".submit-ballot");

        if (!countEl || !submit) {
            return;
        }

        const count = selected(form).length;
        countEl.textContent = count;
        submit.disabled = count === 0;
    }

    function openConfirm(form) {
        pendingForm = form;
        list.innerHTML = "";
        errorLine.textContent = "";

        selected(form).forEach(function (radio) {
            const item = document.createElement("li");

            const position = document.createElement("span");
            position.textContent = radio.dataset.position;

            const name = document.createElement("strong");
            name.textContent = radio.dataset.name;

            item.append(position, name);
            list.appendChild(item);
        });

        modal.hidden = false;
    }

    function closeConfirm() {
        modal.hidden = true;
        pendingForm = null;
        submitButton.disabled = false;
        submitButton.textContent = "Confirm Vote";
    }

    forms.forEach(function (form) {

        refresh(form);

        form.addEventListener("change", function () {
            refresh(form);
        });

        // Clear the pick for one position
        form.querySelectorAll(".clear-pick").forEach(function (button) {
            button.addEventListener("click", function () {
                form.querySelectorAll('input[name="' + button.dataset.name + '"]')
                    .forEach(function (radio) {
                        radio.checked = false;
                    });
                refresh(form);
            });
        });

        form.addEventListener("submit", function (event) {
            event.preventDefault();

            if (selected(form).length === 0) {
                return;
            }

            openConfirm(form);
        });
    });

    cancelButton.addEventListener("click", closeConfirm);

    modal.addEventListener("click", function (event) {
        if (event.target === modal) {
            closeConfirm();
        }
    });

    document.addEventListener("keydown", function (event) {
        if (event.key === "Escape" && !modal.hidden) {
            closeConfirm();
        }
    });

    // Send the ballot
    submitButton.addEventListener("click", async function () {

        if (!pendingForm) {
            return;
        }

        const token = pendingForm.querySelector('[name="csrfmiddlewaretoken"]').value;

        submitButton.disabled = true;
        submitButton.textContent = "Submitting...";
        errorLine.textContent = "";

        try {

            const response = await fetch(pendingForm.dataset.url, {
                method: "POST",
                body: new FormData(pendingForm),
                headers: {
                    "X-CSRFToken": token
                }
            });

            const data = await response.json();

            if (!response.ok || !data.success) {
                errorLine.textContent = data.message || "Unable to submit your ballot.";
                submitButton.disabled = false;
                submitButton.textContent = "Confirm Vote";
                return;
            }

            // The page reloads and shows the "already voted" state
            window.location.reload();

        } catch (error) {

            console.error("Vote error:", error);
            errorLine.textContent = "Unable to connect to the server.";
            submitButton.disabled = false;
            submitButton.textContent = "Confirm Vote";

        }
    });

});