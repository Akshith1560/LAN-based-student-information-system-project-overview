"use strict";
(() => {
    const grid = document.querySelector("#att");
    const display = document.querySelector("#display");
    const note = document.querySelector("#storage-note");
    const key = "campus.studio.display";
    const labels = { P: "Present", L: "Late", A: "Absent" };
    const next = { P: "L", L: "A", A: "P" };
    const states = Array.from({ length: 18 }, (_, i) => i % 7 === 0 ? "A" : i % 5 === 0 ? "L" : "P");
    try {
        if (localStorage.getItem(key) === "full")
            display.value = "full";
    }
    catch {
        note.textContent = "Session only";
    }
    const buttons = states.map((_, i) => {
        const button = document.createElement("button");
        button.className = "cell";
        button.onclick = () => {
            states[i] = next[states[i]];
            paint();
        };
        grid.appendChild(button);
        return button;
    });
    function paint() {
        grid.classList.toggle("expanded", display.value === "full");
        buttons.forEach((button, i) => {
            const status = states[i];
            button.dataset.s = status;
            button.textContent = "S" + String(i + 1).padStart(2, "0") + " · " + (display.value === "full" ? labels[status] : status);
            button.setAttribute("aria-label", "Student " + (i + 1) + ": " + labels[status]);
        });
        const present = states.filter(s => s !== "A").length;
        document.querySelector("#present-ct").textContent = present + " / " + states.length;
        document.querySelector("#pct").textContent = (present / states.length * 100).toFixed(1) + "% PRESENT";
    }
    display.onchange = () => {
        paint();
        try {
            localStorage.setItem(key, display.value);
            note.textContent = "Display saved on this device";
        }
        catch {
            note.textContent = "Session only";
        }
    };
    paint();
})();
