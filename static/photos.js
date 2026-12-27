"use strict";

const JournalPhotos = (() => {
    const base = id => "/api/garden/entries/" + id + "/photos";
    const formats = ["image/jpeg", "image/png", "image/webp", "image/heic", "image/heif"];
    const help = "HEIC, HEIF, JPEG, PNG or WebP · 12 MiB and 26 MP per photo · 12 per entry";

    function selectFiles() {
        const input = document.createElement("input");
        input.type = "file";
        input.accept = "image/*";
        input.multiple = true;
        return input;
    }

    function picker() {
        const label = document.createElement("label");
        label.textContent = "Add photos";
        const input = selectFiles();
        const info = document.createElement("small");
        info.textContent = help;
        label.append(input, info);
        return {label, input};
    }

    function photoType(file) {
        if ((!file.type || file.type === "application/octet-stream") && /\.hei[cf]$/i.test(file.name))
            return "image/heic";
        return file.type;
    }

    function problem(file) {
        if (!formats.includes(photoType(file))) return "Choose HEIC, HEIF, JPEG, PNG or WebP.";
        if (file.size > 12 * 1024 * 1024) return "Choose a photo under 12 MB.";
        return "";
    }

    async function upload(entry, files, status) {
        let done = 0;
        for (const file of files) {
            status.textContent = "Uploading photo " + (done + 1) + " of " + files.length + "…";
            try {
                if (problem(file)) throw Error(problem(file));
                const response = await fetch(base(entry), {
                    method: "POST", body: file, redirect: "error", cache: "no-store",
                    headers: {"Content-Type": photoType(file), "X-VaporGrow-Journal": "1"},
                    signal: AbortSignal.timeout(90000)
                });
                const messages = {
                    401: "Sign in again.", 403: "Photo access denied.", 409: "Photo limit reached.",
                    413: "Photo too large.",
                    503: "Photo storage unavailable.", 507: "Insufficient media space."
                };
                if (response.status === 422) {
                    const result = await response.json().catch(() => ({}));
                    throw Error(result.detail === "Image exceeds 26 MP" ?
                        "Image exceeds 26 MP. Choose a smaller copy." :
                        "Could not read this photo. Try a JPEG export.");
                }
                if (!response.ok) throw Error(messages[response.status] || "Upload failed.");
                const saved = await response.json();
                if (!saved.id) throw Error("Upload unconfirmed.");
                done++;
            } catch (e) {
                return done + " of " + files.length + " confirmed. " + e.message +
                    " Expand entry #" + entry + " and retry the same files.";
            }
        }
        return files.length ? "Photo selection saved." : "";
    }

    function view(url, description) {
        const dialog = document.createElement("dialog");
        dialog.className = "photo-view";
        dialog.setAttribute("aria-label", description);
        const close = document.createElement("button");
        close.textContent = "Close";
        close.onclick = () => dialog.close();
        const image = document.createElement("img");
        image.alt = description;
        image.src = url;
        dialog.append(close, image);
        document.body.append(dialog);
        dialog.onclose = () => dialog.remove();
        dialog.showModal();
    }

    function gallery(entry, canWrite, onCount) {
        const container = document.createElement("div");
        container.className = "journal-photos";
        const grid = document.createElement("div");
        const status = document.createElement("small");
        status.setAttribute("role", "status");
        container.append(grid, status);
        async function refresh(message = "") {
            grid.replaceChildren();
            try {
                const r = await fetch(base(entry), {redirect: "error", cache: "no-store",
                    signal: AbortSignal.timeout(15000)});
                if (!r.ok) throw Error();
                const photos = await r.json();
                onCount?.(photos.length);
                for (const [index, photo] of photos.entries()) {
                    const path = base(entry) + "/" + photo.id;
                    const caption = photo.captured ? photo.captured.replace("T", " ") : "Photo " + (index + 1);
                    const button = document.createElement("button");
                    button.type = "button";
                    const thumb = document.createElement("img");
                    thumb.alt = "Open photo " + (index + 1);
                    thumb.src = path + "/thumb";
                    button.append(thumb, caption);
                    button.onclick = () => view(path + "/image", caption);
                    grid.append(button);
                }
                status.textContent = message;
            } catch {
                status.textContent = message + " Photos unavailable. Refresh the journal to retry.";
            }
        }
        if (canWrite) {
            const {label, input} = picker();
            container.append(label);
            input.onchange = async () => {
                const files = Array.from(input.files);
                input.disabled = true;
                const message = await upload(entry, files, status);
                input.value = "";
                await refresh(message);
                input.disabled = false;
            };
        }
        refresh();
        return container;
    }
    return {picker, gallery, upload, problem};
})();
if (typeof module !== "undefined") module.exports = JournalPhotos;
