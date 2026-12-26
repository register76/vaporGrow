"use strict";

function selectView(hash, available) {
    const requested = hash.replace(/^#\/?/, "").replace(/-heading$/, "");
    return available.includes(requested) ? requested :
        available.includes("garden") ? "garden" : "overview";
}

function startViews() {
    const main = document.querySelector("main");
    const nav = document.querySelector(".section-nav");
    const pages = new Map();
    for (const link of nav.querySelectorAll('a[href^="#"]')) {
        const heading = document.getElementById(link.hash.slice(1));
        if (!heading) continue;
        const key = heading.id.replace(/-heading$/, "");
        pages.set(key, {link, heading, section: heading.closest("main > section")});
        link.href = "#/" + key;
        link.addEventListener("click", event => {
            if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey || event.button) return;
            event.preventDefault();
            navigate(key);
        });
    }
    let current;
    const dialog = document.getElementById("journal-dialog");

    function show(focus) {
        const available = [...pages.keys()].filter(key => !pages.get(key).link.hidden);
        const key = selectView(location.hash, available);
        if (key !== current) {
            if (current === "camera") {
                document.getElementById("movie-player").pause();
                document.getElementById("camera-view").close();
            }
            if (dialog.open && key !== "journal") dialog.close();
            current = key;
            for (const [id, page] of pages) {
                page.section.classList.toggle("active-view", id === key);
                if (id === key) page.link.setAttribute("aria-current", "page");
                else page.link.removeAttribute("aria-current");
            }
            main.classList.add("has-views");
            document.title = pages.get(key).link.title + " | VaporGrow";
            // Charts initially created in hidden containers need their visible dimensions.
            requestAnimationFrame(() => window.dispatchEvent(new Event("resize")));
        }
        if (focus) pages.get(key).heading.focus({preventScroll: true});
        window.scrollTo(0, 0);
    }

    function navigate(key) {
        const hash = "#/" + key;
        if (location.hash !== hash) history.pushState(null, "", hash);
        show(true);
    }

    // Activate the dialog's parent before the journal opens the form.
    document.getElementById("log-event").addEventListener("click", () => navigate("journal"), true);
    window.addEventListener("hashchange", () => show(true));
    // A direct camera link can arrive before the camera list resolves.
    const camera = document.getElementById("camera-link");
    new MutationObserver(() => {
        if ((current === "camera" && camera.hidden) ||
            (current !== "camera" && !camera.hidden && selectView(location.hash, [...pages.keys()]) === "camera"))
            show(false);
    }).observe(camera, {attributes: true, attributeFilter: ["hidden"]});
    show(false);
}

if (typeof module !== "undefined") module.exports = selectView;
else startViews();
