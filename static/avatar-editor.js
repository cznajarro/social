(() => {
    "use strict";

    const form = document.querySelector("#avatar-form");
    if (!form) return;

    const fileInput = document.querySelector("#avatar");
    const editor = document.querySelector("#avatar-editor");
    const canvas = document.querySelector("#avatar-preview");
    const context = canvas.getContext("2d");
    const controls = document.querySelector("#avatar-controls");
    const zoom = document.querySelector("#avatar-zoom");
    const zoomValue = document.querySelector("#avatar-zoom-value");
    const horizontal = document.querySelector("#avatar-x");
    const vertical = document.querySelector("#avatar-y");
    const resetButton = document.querySelector("#avatar-reset");
    const submitButton = document.querySelector("#avatar-submit");
    const status = document.querySelector("#avatar-status");
    const loginLink = document.querySelector("#avatar-login-link");

    let photo = null;
    let selection = 0;
    let uploading = false;
    let drag = null;

    submitButton.disabled = true;

    function showStatus(message, isError = false) {
        status.textContent = message;
        status.classList.toggle("is-error", isError);
    }

    function clamp(value, minimum, maximum) {
        return Math.max(minimum, Math.min(maximum, value));
    }

    // Read the selected photo locally. Modern browsers apply EXIF orientation.
    // Keep a smaller working copy so dragging does not redraw a huge original.
    async function readPhoto(file) {
        const url = URL.createObjectURL(file);
        const image = new Image();

        try {
            image.src = url;
            await image.decode();

            const scale = Math.min(
                1,
                2048 / Math.max(image.naturalWidth, image.naturalHeight)
            );
            const workingCopy = document.createElement("canvas");
            workingCopy.width = Math.max(1, Math.round(image.naturalWidth * scale));
            workingCopy.height = Math.max(1, Math.round(image.naturalHeight * scale));
            const workingContext = workingCopy.getContext("2d");
            workingContext.imageSmoothingQuality = "high";
            workingContext.drawImage(
                image, 0, 0, workingCopy.width, workingCopy.height
            );
            return workingCopy;
        } finally {
            URL.revokeObjectURL(url);
            image.removeAttribute("src");
        }
    }

    // Calculate a square that stays inside the selected image.
    function cropRectangle() {
        const size = Math.min(photo.width, photo.height) / Number(zoom.value);
        const availableX = photo.width - size;
        const availableY = photo.height - size;

        return {
            size,
            availableX,
            availableY,
            x: availableX * Number(horizontal.value) / 100,
            y: availableY * Number(vertical.value) / 100,
        };
    }

    function drawPreview() {
        if (!photo) return;
        const crop = cropRectangle();

        context.clearRect(0, 0, canvas.width, canvas.height);
        context.imageSmoothingQuality = "high";
        context.drawImage(
            photo,
            crop.x, crop.y, crop.size, crop.size,
            0, 0, canvas.width, canvas.height
        );
        zoomValue.textContent = `${Number(zoom.value).toFixed(2)}×`;
    }

    function resetCrop() {
        zoom.value = "1";
        horizontal.value = "50";
        vertical.value = "50";
        drag = null;
        drawPreview();
    }

    fileInput.addEventListener("change", async () => {
        const thisSelection = ++selection;
        const file = fileInput.files[0];

        if (photo) {
            photo.width = 0;
            photo.height = 0;
        }
        photo = null;
        drag = null;
        editor.hidden = true;
        submitButton.disabled = true;
        loginLink.hidden = true;

        if (!file) {
            showStatus("");
            return;
        }

        const allowedTypes = ["image/jpeg", "image/png", "image/webp"];
        if (file.type && !allowedTypes.includes(file.type)) {
            showStatus("Choose a JPEG, PNG, or WebP picture.", true);
            return;
        }

        showStatus("Preparing preview…");

        try {
            const loaded = await readPhoto(file);

            // Ignore an older load if the user has already selected another file.
            if (thisSelection !== selection) {
                loaded.width = 0;
                loaded.height = 0;
                return;
            }

            photo = loaded;
            resetCrop();
            editor.hidden = false;
            submitButton.disabled = false;
            showStatus("Adjust the crop, then tap Upload picture. Nothing has been uploaded yet.");
        } catch {
            if (thisSelection === selection) {
                showStatus("This picture could not be opened. Try another JPEG, PNG, or WebP.", true);
            }
        }
    });

    for (const slider of [zoom, horizontal, vertical]) {
        slider.addEventListener("input", drawPreview);
    }
    resetButton.addEventListener("click", resetCrop);

    // Pointer events handle both a finger on a phone and a mouse on desktop.
    canvas.addEventListener("pointerdown", (event) => {
        if (!photo || uploading || !event.isPrimary || event.button !== 0) return;
        drag = { id: event.pointerId, x: event.clientX, y: event.clientY };
        canvas.setPointerCapture(event.pointerId);
    });

    canvas.addEventListener("pointermove", (event) => {
        if (!drag || drag.id !== event.pointerId || uploading) return;

        const crop = cropRectangle();
        const bounds = canvas.getBoundingClientRect();
        const dx = (event.clientX - drag.x) * crop.size / bounds.width;
        const dy = (event.clientY - drag.y) * crop.size / bounds.height;

        if (crop.availableX > 0) {
            horizontal.value = clamp(
                Number(horizontal.value) - dx / crop.availableX * 100, 0, 100
            );
        }
        if (crop.availableY > 0) {
            vertical.value = clamp(
                Number(vertical.value) - dy / crop.availableY * 100, 0, 100
            );
        }

        drag.x = event.clientX;
        drag.y = event.clientY;
        drawPreview();
    });

    for (const eventName of ["pointerup", "pointercancel", "lostpointercapture"]) {
        canvas.addEventListener(eventName, () => { drag = null; });
    }

    function makeUpload() {
        return new Promise((resolve, reject) => {
            canvas.toBlob((blob) => {
                if (blob) resolve(blob);
                else reject(new Error("Could not prepare this picture. Try selecting it again."));
            }, "image/webp", 0.8);
        });
    }

    async function serverError(response) {
        const html = await response.text();
        const page = new DOMParser().parseFromString(html, "text/html");
        const message = (page.querySelector("p") || page.body).textContent.trim();
        return message.slice(0, 240) || "Upload failed. Please try again.";
    }

    form.addEventListener("submit", async (event) => {
        event.preventDefault();
        if (!photo || uploading) return;

        uploading = true;
        drag = null;
        submitButton.disabled = true;
        fileInput.disabled = true;
        controls.disabled = true;
        form.setAttribute("aria-busy", "true");
        loginLink.hidden = true;
        showStatus("Preparing your cropped picture…");

        try {
            const blob = await makeUpload();
            const extension = blob.type === "image/webp" ? "webp" : "png";

            // Build a fresh form body so the original photo is never included.
            const body = new FormData();
            body.append("csrf_token", form.elements.csrf_token.value);
            body.append("avatar", blob, `avatar.${extension}`);

            showStatus(`Uploading cropped picture (${Math.max(1, Math.round(blob.size / 1024))} KB)…`);
            const response = await fetch(form.action, {
                method: "POST",
                body,
                credentials: "same-origin",
            });

            const destination = new URL(response.url);
            if (response.redirected && destination.pathname === "/login") {
                loginLink.hidden = false;
                throw new Error("Your login expired. Log in again before uploading.");
            }
            if (!response.ok) throw new Error(await serverError(response));

            if (response.redirected && destination.pathname === form.dataset.profileUrl) {
                window.location.assign(destination.href);
                return;
            }

            throw new Error("The server returned an unexpected response. Refresh your profile to check the picture.");
        } catch (error) {
            showStatus(
                error instanceof TypeError
                    ? "Could not reach the server. Check your connection; your crop is still here."
                    : error.message,
                true
            );
        } finally {
            uploading = false;
            submitButton.disabled = !photo;
            fileInput.disabled = false;
            controls.disabled = false;
            form.removeAttribute("aria-busy");
        }
    });
})();
