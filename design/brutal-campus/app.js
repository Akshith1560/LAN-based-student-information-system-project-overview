"use strict";
(() => {
    const STUDENTS = [
        { name: "Aarav K.", st: "P" },
        { name: "Diya M.", st: "P" },
        { name: "Kabir R.", st: "L" },
        { name: "Meera S.", st: "P" },
        { name: "Rohan T.", st: "P" },
    ];
    const roster = document.getElementById("roster");
    const liveCount = document.getElementById("liveCount");
    const sumP = document.getElementById("sumP");
    const sumL = document.getElementById("sumL");
    const sumA = document.getElementById("sumA");
    const queueTag = document.getElementById("queueTag");
    const statusBox = document.getElementById("statusBox");
    const key = "campus.demo.rollcall.v1";
    try {
        const saved = localStorage.getItem(key);
        if (saved && saved.length === STUDENTS.length && /^[PLA]+$/.test(saved)) {
            STUDENTS.forEach((student, i) => {
                student.st = saved[i];
            });
            queueTag.textContent = "LOCAL";
            statusBox.textContent = "Restored sample roll call from this browser.";
        }
    }
    catch {
        statusBox.textContent = "Storage is unavailable. Changes stay in this tab.";
    }
    function render() {
        roster.innerHTML = "";
        STUDENTS.forEach((s, i) => {
            const row = document.createElement("div");
            row.className = "stu";
            row.innerHTML = `<span class="stu-name">${s.name}</span><div class="tog-grp"></div>`;
            const grp = row.querySelector(".tog-grp");
            ["P", "L", "A"].forEach((code) => {
                const b = document.createElement("button");
                b.type = "button";
                b.className = "tog" + (s.st === code ? ` on-${code}` : "");
                b.textContent = code;
                b.setAttribute("aria-pressed", String(s.st === code));
                b.setAttribute("aria-label", `${s.name} ${code}`);
                b.addEventListener("click", () => {
                    s.st = code;
                    queueTag.textContent = "DIRTY";
                    statusBox.textContent = "Unsaved changes";
                    render();
                    roster
                        .querySelectorAll(".tog")[i * 3 + ["P", "L", "A"].indexOf(code)]?.focus({
                        preventScroll: true,
                    });
                });
                grp.appendChild(b);
            });
            roster.appendChild(row);
        });
        const p = STUDENTS.filter((x) => x.st === "P").length;
        const l = STUDENTS.filter((x) => x.st === "L").length;
        const a = STUDENTS.filter((x) => x.st === "A").length;
        liveCount.textContent = `${p} / ${STUDENTS.length} P`;
        sumP.textContent = String(p);
        sumL.textContent = String(l);
        sumA.textContent = String(a);
    }
    document.getElementById("commitBtn").addEventListener("click", () => {
        try {
            localStorage.setItem(key, STUDENTS.map((s) => s.st).join(""));
            queueTag.textContent = "LOCAL";
        }
        catch {
            queueTag.textContent = "UNSAVED";
            statusBox.textContent = "Could not save in this browser.";
            return;
        }
        statusBox.textContent = `SAVED LOCALLY: P=${sumP.textContent} L=${sumL.textContent} A=${sumA.textContent}`;
    });
    render();
})();
