// Camera discovery is independent of the selected environmental sensor.
(() => {
    const section = document.getElementById("camera-section");
    const link = document.getElementById("camera-link");
    const grid = document.getElementById("camera-grid");
    const message = document.getElementById("camera-message");
    const view = document.getElementById("camera-view");
    const cards = new Map();

    function element(tag, text) {
        const node = document.createElement(tag);
        node.textContent = text;
        return node;
    }

    function render(camera) {
        const {id, captured_ms: stamp, mode} = camera;
        let card = cards.get(id);
        if (!card) {
            card = element("article", "");
            card.className = "card";
            cards.set(id, card);
            grid.append(card);
        }
        if (!stamp) {
            card.replaceChildren(element("h3", id), element("p", "Waiting for first capture"));
            delete card.dataset.stamp;
            return;
        }
        const minutes = Math.max(0, Math.floor((Date.now() - stamp) / 60000));
        const profile = globalThis.deviceRegistry?.profile("cameras", id);
        const paused = ["retired", "standby"].includes(profile?.lifecycle);
        const late = Date.now() - stamp >= (profile?.interval ?? 600) * 3000;
        const title = id + (mode === "simulation" ? " · Simulation" : " · Physical camera");
        if (card.dataset.stamp !== String(stamp)) {
            card.dataset.stamp = String(stamp);
            const button = element("button", "");
            button.setAttribute("aria-label", "Expand " + title);
            const image = new Image();
            image.alt = title + " captured " + new Date(stamp).toLocaleString();
            image.onload = () => {
                button.onclick = () => {
                    const large = view.querySelector("img");
                    large.src = image.src;
                    large.alt = image.alt;
                    view.showModal();
                };
                button.disabled = false;
            };
            button.disabled = true;
            image.onerror = () => {
                if (!card.contains(button)) return;
                delete card.dataset.stamp;
                button.replaceWith(element("p", "Image unavailable. Retrying shortly."));
            };
            button.append(image);
            card.replaceChildren(element("h3", title), element("p", ""), button);
            image.src = "/api/cameras/" + encodeURIComponent(id) + "/latest.jpg?captured_ms=" + stamp;
        }
        const status = card.querySelector("p");
        status.className = paused ? "" : late ? "late" : "fresh";
        status.textContent = (paused ? profile.lifecycle : late ? "Stale" : "Current") + " · " + minutes +
            " min ago · " + new Date(stamp).toLocaleString();
    }

    async function refresh() {
        const controller = new AbortController();
        const timer = setTimeout(() => controller.abort(), 10000);
        try {
            const response = await fetch("/api/cameras", {cache: "no-store", signal: controller.signal});
            if (!response.ok) throw Error();
            const cameras = await response.json();
            if (!Array.isArray(cameras)) throw Error();
            section.hidden = link.hidden = cameras.length === 0;
            message.textContent = "";
            for (const [id, card] of cards) {
                if (!cameras.some(camera => camera.id === id)) {
                    card.remove();
                    cards.delete(id);
                }
            }
            cameras.forEach(render);
            globalThis.renderDevices?.("cameras", cameras);
        } catch {
            globalThis.renderDevices?.("cameras", null);
            section.hidden = link.hidden = false;
            message.textContent = "Camera status unavailable. Retrying shortly.";
            grid.replaceChildren();
            cards.clear();
        } finally {
            clearTimeout(timer);
            setTimeout(refresh, 60000);
        }
    }
    refresh();
})();
