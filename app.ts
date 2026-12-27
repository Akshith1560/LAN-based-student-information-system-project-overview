type RecordData = Record<string, unknown>;
type Data = Record<string, string>;
type Task = () => void | Promise<void>;
function el<K extends keyof HTMLElementTagNameMap>(
  tag: K,
  text = "",
  cls = "",
) {
  const x = document.createElement(tag);
  x.textContent = text;
  x.className = cls;
  return x;
}
function by<T extends HTMLElement = HTMLElement>(s: string) {
  const x = document.querySelector<T>(s);
  if (!x) throw Error("Missing page element");
  return x;
}
const page = by("#page"),
  nav = by("nav"),
  notice = by("#notice"),
  alertBox = by("#error"),
  today = document.body.dataset.today || "",
  csrf = by<HTMLInputElement>("[name=csrfmiddlewaretoken]").value;
let me: Data = {},
  dirty = false,
  busy = false,
  timeout: number;
const drafts = new Set<HTMLFormElement>();
const channel = new BroadcastChannel("sis");
channel.onmessage = () => {
  dirty = false;
  drafts.clear();
  page.replaceChildren();
  nav.replaceChildren();
  location.reload();
};
window.onpageshow = (e) => {
  if (e.persisted) location.reload();
};
window.onoffline = () => {
  notice.textContent = "Offline. Keep this tab open to preserve edits.";
};
window.ononline = () => {
  notice.textContent = "Connection restored. Check before retrying.";
};
window.onbeforeunload = (e) => {
  if (dirty) e.preventDefault();
};
function obj(x: unknown): RecordData {
  if (!x || typeof x !== "object" || Array.isArray(x))
    throw Error("Unexpected server response.");
  return Object.fromEntries(Object.entries(x));
}
function flat(x: unknown): Data {
  const o = obj(x);
  return Object.fromEntries(
    Object.entries(o)
      .filter(([, v]) => typeof v !== "object" || v === null)
      .map(([k, v]) => [k, String(v ?? "")]),
  );
}
async function api(path: string, body?: RecordData): Promise<RecordData> {
  const res = await fetch("/api/v1/" + path, {
    method: body ? "POST" : "GET",
    headers: { "X-CSRFToken": csrf, "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal: AbortSignal.timeout(15000),
  }).catch(() => {
    throw Error(
      body
        ? "Connection interrupted. Check the saved record before submitting again."
        : "Connection interrupted. Reconnect and try again.",
    );
  });
  if (res.status === 204) return {};
  const data: unknown = await res.json();
  if (!res.ok) {
    if (res.status === 401 && path !== "login") {
      dirty = false;
      drafts.clear();
      signIn();
    }
    const err = flat(obj(data).error);
    throw Error(err.message + " · " + err.requestId);
  }
  clearTimeout(timeout);
  timeout = window.setTimeout(() => {
    dirty = false;
    drafts.clear();
    location.reload();
  }, 900000);
  return Array.isArray(data) ? { data } : obj(data);
}
async function confirmAction(
  heading: string,
  messageText: string,
  confirmLabel: string,
  eyebrowText: string,
  destructive = false,
): Promise<boolean> {
  const dialog = el("dialog", "", "confirm-dialog");
  const content = el("div");
  const eyebrow = el("small", eyebrowText, "eyebrow");
  const title = el("h2", heading);
  const message = el("p", messageText);
  const actions = el("div", "", "dialog-actions");
  const cancel = el(
    "button",
    eyebrowText === "Unsaved changes" ? "Keep editing" : "Cancel",
    "secondary",
  );
  const confirm = el("button", confirmLabel, destructive ? "danger" : "");
  cancel.type = "button";
  confirm.type = "button";
  cancel.onclick = () => dialog.close("cancel");
  confirm.onclick = () => dialog.close("confirm");
  dialog.setAttribute("aria-labelledby", "confirm-title");
  dialog.setAttribute("aria-describedby", "confirm-message");
  title.id = "confirm-title";
  message.id = "confirm-message";
  actions.append(cancel, confirm);
  content.append(eyebrow, title, message, actions);
  dialog.append(content);
  document.body.append(dialog);
  const result = new Promise<boolean>((resolve) => {
    dialog.addEventListener(
      "close",
      () => {
        const accepted = dialog.returnValue === "confirm";
        dialog.remove();
        resolve(accepted);
      },
      { once: true },
    );
    dialog.addEventListener(
      "cancel",
      (event) => {
        event.preventDefault();
        dialog.close("cancel");
      },
      { once: true },
    );
  });
  dialog.showModal();
  cancel.focus();
  return result;
}
function confirmDiscard() {
  return confirmAction(
    "Leave this page?",
    "This page has unsaved edits. Leaving now will discard them.",
    "Discard edits",
    "Unsaved changes",
    true,
  );
}
async function run(fn: Task, discard = true, announce = true) {
  if (busy || (discard && dirty && !(await confirmDiscard()))) return;
  busy = true;
  alertBox.textContent = "";
  if (announce) notice.textContent = "Working…";
  page.inert = true;
  document.querySelectorAll("button").forEach((b) => (b.disabled = true));
  try {
    await fn();
  } catch (e) {
    alertBox.textContent =
      e instanceof Error ? e.message : "Request failed. Try again.";
    if (!dirty) alertBox.append(btn("Reload", () => location.reload(), true));
    alertBox.focus();
  } finally {
    page.inert = false;
    busy = false;
    if (announce && notice.textContent === "Working…") notice.textContent = "";
    document.querySelectorAll("button").forEach((b) => (b.disabled = false));
  }
}
function btn(label: string, fn: Task, secondary = false) {
  const b = el("button", label, secondary ? "secondary" : "");
  b.type = "button";
  b.onclick = () => run(fn);
  return b;
}
function navButton(label: string, fn: Task) {
  const item = btn(label, fn, true);
  item.dataset.section = label;
  return item;
}
function pageDescription(title: string) {
  if (title === "Staff accounts") return "Manage staff access for your school.";
  if (title === "Activity log")
    return "Review administrative activity and request references.";
  if (title === "Students" || title === "Archived students")
    return "Find and manage student records held on this school network.";
  if (title.startsWith("Admission "))
    return "Student identity, enrollment periods and report history.";
  if (title === "Student report")
    return "Attendance totals and assessment results for this enrollment.";
  if (title === "Classes" || title === "Closed classes")
    return "View classes, teaching assignments and learning activity.";
  if (title === "Change password")
    return "Keep your staff account secure with a private password.";
  return "CampusOS staff workspace · School network";
}
function sectionForTitle(title: string) {
  if (title === "Staff accounts") return "Staff";
  if (title === "Activity log") return "Activity log";
  if (title === "Change password") return "Password";
  if (/^(Students|Archived students|Student report|Admission )/.test(title))
    return "Students";
  return "Classes";
}
function showPage(title: string) {
  dirty = false;
  drafts.clear();
  const heading = el("div", "", "page-heading");
  heading.append(
    el("small", me.username ? me.username + " / " + me.role : "Staff access"),
    el("h1", title),
    el("p", pageDescription(title)),
  );
  page.replaceChildren(heading);
  const active = sectionForTitle(title);
  for (const item of nav.querySelectorAll<HTMLButtonElement>(
    "button[data-section]",
  )) {
    const selected = item.dataset.section === active;
    item.classList.toggle("is-current", selected);
    if (selected) item.setAttribute("aria-current", "page");
    else item.removeAttribute("aria-current");
  }
  document.title = title + " · CampusOS Student System";
  by("#content").focus();
}
function panel(title: string) {
  const x = el("section");
  x.append(el("h2", title));
  page.append(x);
  return x;
}
function row(parent: HTMLElement, title: string, sub = "") {
  const x = el("div", "", "row"),
    y = el("div");
  y.append(el("strong", title), el("p", sub));
  x.append(y);
  parent.append(x);
  return x;
}
function cell(text: string, cls = ""): HTMLTableCellElement {
  const c = el("td", text, cls);
  return c;
}
function headerCell(text: string): HTMLTableCellElement {
  const c = el("th", text);
  c.setAttribute("scope", "col");
  return c;
}
function dataTable(
  parent: HTMLElement,
  headers: string[],
  rows: Array<Array<unknown>>,
  numeric = false,
) {
  const wrap = el("div", "", "table-wrap");
  const table = el("table", "", "data");
  const thead = el("thead");
  const tr = el("tr");
  for (const h of headers) tr.append(headerCell(h));
  thead.append(tr);
  table.append(thead);
  const tbody = el("tbody");
  for (const rowCells of rows) {
    const tr = el("tr");
    for (const c of rowCells) {
      let td: HTMLTableCellElement;
      if (typeof c === "string") {
        td = cell(c);
        if (numeric) td.setAttribute("numeric", "");
      } else if (c instanceof HTMLElement) {
        td = el("td");
        td.append(c);
      } else {
        td = cell(String(c ?? ""));
        if (numeric) td.setAttribute("numeric", "");
      }
      tr.append(td);
    }
    tbody.append(tr);
  }
  table.append(tbody);
  wrap.append(table);
  parent.append(wrap);
  return table;
}
function describeControls(container: HTMLElement, ids: string) {
  for (const control of container.querySelectorAll(
    "button, summary, select, input",
  ))
    control.setAttribute("aria-describedby", ids);
}
function rowAction(record: HTMLElement, id: string, label: string, task: Task) {
  const identity = record.firstElementChild!;
  identity.id = id;
  const action = btn(label, task);
  action.setAttribute("aria-describedby", identity.id);
  record.append(action);
}
type Options = string[][];
function field(
  name: string,
  label: string,
  type: string | Options = "text",
  value = "",
  required = true,
) {
  const l = el("label", label),
    i = typeof type === "string" ? el("input") : el("select");
  if (i instanceof HTMLSelectElement && Array.isArray(type)) {
    i.add(new Option("Select…", ""));
    for (const [v, t] of type) i.add(new Option(t, v));
  }
  if (i instanceof HTMLInputElement && typeof type === "string") {
    i.type = type;
    if (type === "number") {
      i.min = "0";
      i.step = "0.01";
    }
    if (type === "password")
      i.autocomplete =
        name === "temporaryPassword" || name === "new"
          ? "new-password"
          : "current-password";
  }
  i.setAttribute("aria-label", label);
  i.name = name;
  i.value = value;
  i.required = required;
  l.append(i);
  return l;
}
function form(
  parent: HTMLElement,
  label: string,
  inputs: HTMLElement[],
  save: (d: Data) => Promise<void>,
) {
  const f = el("form", "", "form-layout");
  f.append(...inputs, el("button", label));
  f.oninput = () => {
    dirty = true;
    drafts.add(f);
  };
  f.onsubmit = (e) => {
    e.preventDefault();
    const data = Object.fromEntries(
      Array.from(new FormData(f), ([k, v]) => [k, String(v)]),
    );
    run(
      () => save(data),
      Array.from(drafts).some((form) => form !== f),
    );
  };
  parent.append(f);
  return f;
}
function edit(parent: HTMLElement, label: string) {
  const x = el("details");
  x.append(el("summary", label));
  parent.append(x);
  return x;
}
function done() {
  dirty = false;
  drafts.clear();
  notice.textContent = "Saved.";
}
async function leave() {
  await api("logout", {});
  dirty = false;
  drafts.clear();
  channel.postMessage("logout");
  location.reload();
}
function signIn() {
  nav.replaceChildren();
  me = {};
  page.replaceChildren();
  const shell = el("section", "", "login"),
    art = el("div", "", "art"),
    box = el("div");
  art.append(
    el("small", "SCHOOL NETWORK   /   STAFF"),
    el("h1", "Your school, in one place."),
    el("p", "Student records, attendance and results on your local network."),
  );
  box.append(el("h2", "Staff sign in"));
  form(
    box,
    "Sign in",
    [field("username", "Username"), field("password", "Password", "password")],
    async (d) => {
      await api("login", d);
      channel.postMessage("login");
      dirty = false;
      drafts.clear();
      location.reload();
    },
  );
  shell.append(art, box);
  page.append(shell);
}
function password() {
  showPage("Change password");
  form(
    panel("Use at least 12 characters"),
    "Change and sign out",
    [
      field("current", "Current password", "password"),
      field("new", "New password", "password"),
    ],
    async (d) => {
      await api("password", d);
      dirty = false;
      drafts.clear();
      channel.postMessage("logout");
      location.reload();
    },
  );
}
const roles = ["teacher", "registrar", "admin"].map((s) => [s, s]);
async function readPage(path: string, after: string) {
  const response = await api(
    path +
      (path.includes("?") ? "&" : "?") +
      "after=" +
      encodeURIComponent(after),
  );
  if (!Array.isArray(response.data))
    throw Error("Unexpected list. Reload and try again.");
  return {
    info: flat(response),
    rows: response.data.map(flat),
    next: flat(response.pagination).nextCursor,
  };
}
type ChoicePage = Pick<Awaited<ReturnType<typeof readPage>>, "rows" | "next">;
function choices(
  name: string,
  label: string,
  path: string,
  plural: string,
  initial: ChoicePage,
  option: (item: Data) => [string, string],
  selected?: [string, string],
) {
  const box = el("div", "", "choices");
  const control = field(name, label, []);
  const node = control.querySelector("select");
  if (!node) throw Error("Missing list control.");
  const select = node;
  const controls = el("div");
  box.append(control, controls);
  function draw(result: ChoicePage, after: string, first = false) {
    const current = select.selectedOptions.item(0);
    const keep = first
      ? selected
      : current?.value
        ? [current.value, current.text]
        : undefined;
    const pairs = result.rows.map(option);
    select.replaceChildren(new Option("Select…", ""));
    if (keep && !pairs.some(([value]) => value === keep[0]))
      select.add(new Option(keep[1], keep[0]));
    for (const [value, text] of pairs) select.add(new Option(text, value));
    select.value = keep?.[0] ?? "";
    controls.replaceChildren();
    function link(text: string, cursor: string) {
      const button = el("button", text + " " + plural, "secondary");
      button.type = "button";
      const context = select.getAttribute("aria-describedby");
      if (context) button.setAttribute("aria-describedby", context);
      button.onclick = () =>
        run(async () => {
          const data = await readPage(path, cursor);
          draw(data, cursor);
          requestAnimationFrame(() => select.focus());
        }, false);
      controls.append(button);
    }
    if (after) link("First", "");
    if (result.next) link("Next", result.next);
  }
  draw(initial, "", true);
  return box;
}
function pager(
  after: string,
  next: string | undefined,
  load: (cursor: string) => Promise<void>,
) {
  if (after) page.append(btn("First page", () => load(""), true));
  if (next) page.append(btn("Next page", () => load(next)));
}
async function staff(after = "") {
  const { rows: accounts, next } = await readPage("staff", after);
  showPage("Staff accounts");
  form(
    panel("Add staff"),
    "Create account",
    [
      field("username", "Username"),
      field("role", "Role", roles),
      field(
        "temporaryPassword",
        "Temporary password · 12+ characters",
        "password",
      ),
    ],
    async (d) => {
      await api("staff", d);
      done();
      await staff();
    },
  );
  const p = panel("Directory");
  for (const a of accounts) {
    const x = row(
      p,
      a.username!,
      a.role +
        (a.active === "false"
          ? " · Suspended"
          : a.must_change === "true"
            ? " · Password change required"
            : ""),
    );
    if (a.id === me.id) continue;
    const manage = edit(x, "Manage " + a.username);
    async function update(d: RecordData) {
      await api("staff/" + a.id, { version: a.version, ...d });
      done();
      await staff();
    }
    form(manage, "Change role", [field("role", "Role", roles, a.role)], update);
    form(
      manage,
      "Reset and activate",
      [field("temporaryPassword", "Temporary password", "password")],
      update,
    );
    if (a.active === "true")
      manage.append(
        btn(
          "Suspend",
          async () => {
            if (
              await confirmAction(
                "Suspend staff account?",
                "Suspend " +
                  a.username +
                  "? Their access will be revoked immediately.",
                "Suspend account",
                "Staff access",
                true,
              )
            )
              await update({ suspend: true });
          },
          true,
        ),
      );
  }
  pager(after, next, staff);
}
async function audit(after = "") {
  const result = await api("audit?after=" + encodeURIComponent(after));
  const events = Array.isArray(result.data) ? result.data.map(flat) : [];
  showPage("Activity log");
  const section = panel("Latest actions");
  dataTable(
    section,
    ["Action", "Actor", "Occurred", "Reason", "Request ID"],
    events.map((e) => [
      e.action + " · " + e.entity + " " + e.target,
      "Staff " + (e.actor_id || "—"),
      e.occurred,
      e.reason,
      e.request_id,
    ]),
    true,
  );
  const next = flat(result.pagination).nextCursor;
  if (next) page.append(btn("Older events", () => audit(next)));
}
async function students(archived = false, search: Data = {}, after = "") {
  const result = await api("students/search", {
    after,
    ...search,
    archived: String(archived),
  });
  const results = Array.isArray(result.data) ? result.data.map(flat) : [];
  showPage(archived ? "Archived students" : "Students");
  if (!archived)
    form(
      panel("New student"),
      "Register student",
      [field("name", "Full name"), field("admission", "Admission number")],
      async (d) => {
        const s = flat(await api("students", d));
        done();
        await detail(s.id!);
      },
    );
  const p = panel("Directory");
  form(
    p,
    "Search",
    [
      field("namePrefix", "Name starts with", "text", search.namePrefix, false),
      field("admission", "Admission number", "text", search.admission, false),
    ],
    (d) => students(archived, d),
  );
  p.append(
    btn("Reset filters", () => students(archived), true),
    btn(
      archived ? "Active students" : "Archive",
      () => students(!archived),
      true,
    ),
  );
  if (!results.length) {
    const filtered = search.namePrefix || search.admission;
    p.append(
      el(
        "p",
        filtered
          ? "No students match this view."
          : archived
            ? "No archived students."
            : "No students yet. Register the first student above.",
      ),
    );
  }
  dataTable(
    p,
    ["Student", "Admission", "Action"],
    results.map((s) => [
      el("strong", s.name!),
      "Admission " + s.admission,
      (() => {
        const b = btn("Open record", () => detail(s.id!));
        b.setAttribute("aria-describedby", "student-" + s.id);
        return b;
      })(),
    ]),
  );
  const next = flat(result.pagination).nextCursor;
  if (next)
    p.append(btn("Next students", () => students(archived, search, next)));
}
async function detail(id: string, after = "") {
  const path = "students/" + id,
    { info: s, rows: history, next } = await readPage(path, after),
    groups = s.archived === "false" ? await readPage("classes", "") : null;
  showPage(s.name!);
  const p = panel("Admission " + s.admission);
  form(
    p,
    "Save name",
    [field("name", "Full name", "text", s.name)],
    async (d) => {
      await api(path, { ...d, version: s.version });
      done();
      await detail(id);
    },
  );
  p.append(
    btn(
      s.archived === "true" ? "Restore student" : "Archive student",
      async () => {
        const archiving = s.archived !== "true";
        if (
          await confirmAction(
            archiving ? "Archive student?" : "Restore student?",
            archiving
              ? "The student record will move out of the active directory. Enrollment history and reports are retained."
              : "The student record will return to the active directory.",
            archiving ? "Archive record" : "Restore record",
            "Student record",
            archiving,
          )
        ) {
          await api(path, {
            archived: archiving,
            version: s.version,
          });
          done();
          await students();
        }
      },
      true,
    ),
  );
  if (groups?.rows.length) {
    const prior = history
      .filter((e) => e.closed === "false")
      .map((e) => [e.id!, e.label + " · " + e.starts + " – " + e.ends]);
    const enrollmentPanel = panel("Enroll or transfer");
    if (after || next)
      enrollmentPanel.append(
        el(
          "p",
          "Transfer choices use open classes on this history page. Choose the history page before entering dates.",
        ),
      );
    form(
      enrollmentPanel,
      "Enroll",
      [
        choices("group", "Class", "classes", "classes", groups, (g) => [
          g.id!,
          g.label + " · " + g.starts + " – " + g.ends,
        ]),
        field("starts", "Start", "date", today),
        field("ends", "End", "date"),
        field("previous", "Transfer from (optional)", prior, "", false),
      ],
      async (d) => {
        const old = history.find((x) => x.id === d.previous);
        await api("classes/" + d.group + "/enrollments", {
          student: id,
          starts: d.starts,
          ends: d.ends,
          prior: old ? { id: old.id, version: old.version } : undefined,
        });
        done();
        await detail(id);
      },
    );
  }
  const h = panel("Enrollment history");
  if (!history.length)
    h.append(el("p", "No enrollments yet. Create a class before enrolling."));
  for (const e of history) {
    const x = row(h, e.label!, e.starts + " – " + e.ends);
    const periodId = "period-" + e.id;
    rowAction(x, periodId, "View report", () => report(id, e.id!));
    if (e.closed === "false" && s.archived === "false") {
      const editor = edit(x, "End enrollment");
      form(
        editor,
        "Save end date",
        [field("ends", "Last day", "date", e.ends)],
        async (d) => {
          await api("enrollments/" + e.id, { ...d, version: e.version });
          done();
          await detail(id);
        },
      );
      describeControls(editor, periodId);
    }
  }
  pager(after, next, (cursor) => detail(id, cursor));
}
async function report(
  id: string,
  enrollment: string,
  after = "",
  printing = false,
) {
  const path =
      "students/" +
      id +
      "/report?enrollment=" +
      enrollment +
      (printing ? "&print=1" : "&after=" + encodeURIComponent(after)),
    r = await api(path),
    s = flat(r.student),
    e = flat(r.period),
    counts = flat(r.counts);
  const items = Array.isArray(r.data) ? r.data.map(flat) : [];
  showPage("Student report");
  row(
    panel(e.label!),
    s.name!,
    s.admission + " · " + e.starts + " – " + e.ends,
  );
  const a = panel("Recorded attendance");
  dataTable(
    a,
    ["Status", "Students"],
    statuses.map((k) => [k[0]!, counts[k[0]!] || "0"]),
    true,
  );
  const p = panel("Assessments");
  dataTable(
    p,
    ["Assessment", "Date", "Score / Maximum"],
    items.map((x) => [
      x.title!,
      x.day!,
      (x.points || "Ungraded") + " / " + x.maximum,
    ]),
    true,
  );
  if (!items.length) p.append(el("p", "No assessments."));
  const next = flat(r.pagination).nextCursor;
  if (next || after) {
    p.prepend(
      el("p", "Partial results. Use Print report to include all assessments."),
    );
  }
  if (next) p.append(btn("Next results", () => report(id, enrollment, next)));
  if (after) p.append(btn("First results", () => report(id, enrollment)));
  page.append(
    btn("Print report", async () => {
      if (next || after) await report(id, enrollment, "", true);
      window.print();
    }),
    btn("Student record", () => detail(id), true),
  );
}
async function classesPage(closed = false, after = "") {
  const reg = me.role === "registrar",
    { rows: groups, next } = await readPage("classes?closed=" + closed, after),
    teachers = reg && !closed ? await readPage("teachers", "") : null;
  const teacherChoice = (g?: Data) =>
    choices(
      "teacher",
      "Teacher",
      "teachers",
      "teachers",
      teachers ?? { rows: [], next: undefined },
      (t) => [t.id!, t.username!],
      g ? [g.teacher_id!, g.teacher!] : undefined,
    );
  showPage(closed ? "Closed classes" : "Classes");
  if (reg && !closed) {
    const p = panel("New class");
    if (!teachers?.rows.length)
      p.append(el("p", "Ask an administrator to add a teacher first."));
    else
      form(
        p,
        "Create class",
        [
          field("label", "Class name"),
          teacherChoice(),
          field("starts", "Start", "date", today),
          field("ends", "End", "date"),
        ],
        async (d) => {
          await api("classes", d);
          done();
          await classesPage();
        },
      );
  }
  page.append(
    btn(
      closed ? "Open classes" : "Closed classes",
      () => classesPage(!closed),
      true,
    ),
  );
  if (!groups.length) page.append(el("p", "No classes in this view."));
  const grid = el("div", "", "grid");
  page.append(grid);
  for (const g of groups) {
    const card = el("article");
    grid.append(card);
    const name = el("h2", g.label);
    const term = el("p", g.teacher + " · " + g.starts + " – " + g.ends);
    name.id = "class-name-" + g.id;
    term.id = "class-term-" + g.id;
    card.append(
      name,
      term,
      btn(reg ? "Roster" : "Attendance", () => register(g)),
    );
    if (!reg) card.append(btn("Assessments", () => assessments(g), true));
    if (reg && !closed) {
      const p = edit(card, "Manage class");
      async function update(d: RecordData) {
        await api("classes/" + g.id, { ...d, version: g.version });
        done();
        await classesPage();
      }
      form(p, "Reassign", [teacherChoice(g)], update);
      if (g.ends! < today)
        p.append(
          btn("Close class", async () => {
            if (
              await confirmAction(
                "Close this class?",
                "Closing a class is permanent and freezes its attendance and assessment records.",
                "Close class",
                "Class management",
                true,
              )
            )
              await update({ close: true });
          }),
        );
    }
    describeControls(card, name.id + " " + term.id);
  }
  pager(after, next, (cursor) => classesPage(closed, cursor));
}
async function assessments(g: Data, after = "") {
  const path = "classes/" + g.id + "/assessments",
    { rows: items, next } = await readPage(path, after);
  showPage(g.label + " · Assessments");
  if (g.closed === "false")
    form(
      panel("New assessment"),
      "Add assessment",
      [
        field("title", "Title"),
        field("day", "Date", "date", today),
        field("maximum", "Maximum", "number", "100"),
      ],
      async (d) => {
        await api(path, d);
        done();
        await assessments(g);
      },
    );
  const p = panel("Gradebook");
  if (!items.length) p.append(el("p", "No assessments yet."));
  else
    dataTable(
      p,
      ["Assessment", "Date", "Maximum", "Action"],
      items.map((t) => [
        t.title!,
        t.day!,
        t.maximum + " points",
        (() => {
          const b = btn("Scores", () => register(g, t));
          b.setAttribute("aria-describedby", "assessment-" + t.id);
          return b;
        })(),
      ]),
      true,
    );
  pager(after, next, (cursor) => assessments(g, cursor));
}
const statuses = ["present", "absent", "late", "excused"].map((s) => [s, s]);
async function register(
  g: Data,
  test?: Data,
  date = today < g.starts! ? g.starts! : today > g.ends! ? g.ends! : today,
  after = "",
) {
  const reg = me.role === "registrar",
    readonly = reg || g.closed === "true";
  const path = test
    ? "assessments/" + test.id + "/scores"
    : "classes/" + g.id + (reg ? "/roster" : "/attendance");
  const response = await api(
    path +
      "?" +
      (test ? "" : "day=" + date + "&") +
      "after=" +
      encodeURIComponent(after),
  );
  const roster = Array.isArray(response.data) ? response.data.map(flat) : [];
  showPage(
    g.label + " · " + (test ? test.title : reg ? "Roster" : "Attendance"),
  );
  if (!test)
    form(
      panel("Class day"),
      "Show date",
      [field("day", "Date", "date", date)],
      (d) => register(g, undefined, d.day),
    );
  const p = panel(test ? "Scores out of " + test.maximum : "Students");
  if (!roster.length) {
    p.append(el("p", "No students enrolled on this date."));
  } else {
    const key = test ? "points" : "status";
    const table = el("table", "", "data");
    const thead = el("thead");
    const hrow = el("tr");
    hrow.append(
      headerCell("Student"),
      headerCell("Admission"),
      headerCell(test ? "Points" : "Status"),
    );
    thead.append(hrow);
    table.append(thead);
    const tbody = el("tbody");
    table.append(tbody);
    const inputs: HTMLElement[] = [];
    for (const s of roster) {
      const tr = el("tr");
      const admission = el("span", "Admission " + s.admission);
      admission.id = "admission-" + s.enrollment;
      admission.style.display = "block";
      admission.style.color = "var(--sys-color-on-surface-variant)";
      admission.style.fontSize = "13px";
      const idCell = el("td");
      idCell.append(el("strong", s.name!), admission);
      tr.append(idCell);
      tr.append(el("td", "Admission " + s.admission));
      const valueCell = el("td");
      if (readonly) {
        valueCell.append(el("strong", s[key] || "Unrecorded"));
      } else {
        const label = field(
          s.enrollment!,
          s.name + " · " + key,
          test ? "number" : statuses,
          s[key],
          false,
        );
        const input = label.querySelector("input,select");
        if (!input) throw Error("Missing roster control.");
        input.setAttribute("aria-describedby", admission.id);
        valueCell.append(input);
        inputs.push(input as HTMLElement);
      }
      tr.append(valueCell);
      tbody.append(tr);
    }
    p.append(table);
    if (!readonly) {
      const f = el("form", "", "form-layout register");
      table.remove();
      f.append(table);
      f.append(
        field(
          "reason",
          "Reason for corrections",
          [
            ["correction", "Entry correction"],
            ["review", "Review"],
            ["excused", "Excused"],
          ],
          "",
          false,
        ),
        el("button", "Save changes"),
      );
      f.oninput = () => {
        dirty = true;
        drafts.add(f);
      };
      f.onsubmit = (e) => {
        e.preventDefault();
        const data = Object.fromEntries(
          Array.from(new FormData(f), ([k, v]) => [k, String(v)]),
        );
        run(
          () => {
            const rows = roster
              .filter((s) => data[s.enrollment!] !== s[key])
              .map((s) => ({
                enrollment: s.enrollment,
                version: s.version,
                [key]: data[s.enrollment!],
                reason: data.reason,
              }));
            if (!rows.length) {
              notice.textContent = "No changes.";
              return;
            }
            return api(path, {
              day: test ? undefined : date,
              rows,
            }).then(() => {
              done();
              return register(g, test, date, after);
            });
          },
          Array.from(drafts).some((form) => form !== f),
        );
      };
      p.append(f);
    }
  }
  const next = flat(response.pagination).nextCursor;
  if (next) page.append(btn("Next page", () => register(g, test, date, next)));
  if (after) page.append(btn("First page", () => register(g, test, date)));
}
async function start() {
  if (document.body.dataset.session !== "yes") {
    signIn();
    return;
  }
  try {
    me = flat(await api("me"));
  } catch (e) {
    if (!document.querySelector(".login")) throw e;
    return;
  }
  if (me.must_change === "true") {
    nav.append(btn("Sign out", leave));
    password();
    return;
  }
  let home: Task = () => classesPage();
  if (me.role === "admin") {
    nav.append(navButton("Staff", staff), navButton("Activity log", audit));
    home = staff;
  } else {
    if (me.role === "registrar") {
      nav.append(navButton("Students", () => students()));
      home = () => students();
    }
    nav.append(navButton("Classes", () => classesPage()));
  }
  nav.append(navButton("Password", password), btn("Sign out", leave));
  await home();
}
run(start, false, false);
