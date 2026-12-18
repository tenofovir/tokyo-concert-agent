(() => {
  const monthButtons = [...document.querySelectorAll("[data-month-select]")];
  const viewButtons = [...document.querySelectorAll("[data-view-select]")];
  const languageLinks = [...document.querySelectorAll("[data-language-page]")];
  const groups = [...document.querySelectorAll("[data-group]")];
  const query = document.getElementById("query");
  const venue = document.getElementById("venue");
  const ticket = document.getElementById("ticket");
  const priority = document.getElementById("priority");
  const newOnly = document.getElementById("new-only");
  const empty = document.getElementById("empty");
  const result = document.getElementById("result-count");
  const resultsBar = document.querySelector(".results-bar");
  const language = document.documentElement.lang;
  const normal = (text) => text.normalize("NFKD").replace(/(\p{Script=Latin})\p{M}+/gu, "$1").toLocaleLowerCase(language);
  const settings = new URLSearchParams(location.search);

  let month = monthButtons.find((button) => button.dataset.monthSelect === settings.get("month"))?.dataset.monthSelect
    || monthButtons[0]?.dataset.monthSelect || "";
  let view = viewButtons.find((button) => button.dataset.viewSelect === settings.get("view"))?.dataset.viewSelect
    || "eligible";
  query.value = settings.get("q") || "";
  for (const filter of [venue, ticket, priority]) {
    const value = settings.get(filter.id);
    if ([...filter.options].some((option) => option.value === value)) filter.value = value;
  }
  newOnly.checked = settings.get("new") === "1";

  function choose(buttons, attribute, value) {
    for (const button of buttons) {
      button.setAttribute("aria-pressed", String(button.dataset[attribute] === value));
    }
  }

  function update() {
    const words = normal(query.value).trim().split(/\s+/).filter(Boolean);
    let count = 0;
    for (const section of groups) {
      let groupCount = 0;
      for (const row of section.querySelectorAll(".event")) {
        const data = row.dataset;
        const visible = data.month === month
          && (view === "all" || view === data.view)
          && (!venue.value || venue.value === data.venue + "|" + data.hall)
          && (!ticket.value || ticket.value === data.ticket)
          && (!priority.value || priority.value === data.priority)
          && (!newOnly.checked || data.new === "1")
          && words.every((word) => normal(data.search).includes(word));
        row.hidden = !visible;
        if (visible) groupCount++;
      }
      section.hidden = groupCount === 0;
      count += groupCount;
    }
    empty.hidden = count !== 0;
    const monthLabel = monthButtons.find((button) => button.dataset.monthSelect === month)?.querySelector("span").textContent || "";
    result.textContent = language === "en"
      ? `${monthLabel} · ${count} ${count === 1 ? "concert" : "concerts"}`
      : `${monthLabel} · ${count} ${language === "ja" ? "公演" : "场"}`;
    const params = new URLSearchParams({ month });
    if (view !== "eligible") params.set("view", view);
    if (query.value) params.set("q", query.value);
    for (const filter of [venue, ticket, priority]) {
      if (filter.value) params.set(filter.id, filter.value);
    }
    if (newOnly.checked) params.set("new", "1");
    const linkedEvent = document.getElementById(location.hash.slice(1));
    const hash = linkedEvent?.classList.contains("event") && !linkedEvent.hidden ? location.hash : "";
    for (const link of languageLinks) {
      link.href = link.dataset.languagePage + "?" + params + hash;
    }
  }

  function reset() {
    query.value = "";
    venue.value = "";
    ticket.value = "";
    priority.value = "";
    newOnly.checked = false;
    update();
  }

  for (const button of monthButtons) {
    button.addEventListener("click", () => {
      month = button.dataset.monthSelect;
      choose(monthButtons, "monthSelect", month);
      update();
      if (resultsBar.getBoundingClientRect().top < 0) window.scrollTo(0, 0);
    });
  }
  for (const button of viewButtons) {
    button.addEventListener("click", () => {
      view = button.dataset.viewSelect;
      choose(viewButtons, "viewSelect", view);
      update();
    });
  }
  query.addEventListener("input", update);
  for (const filter of [venue, ticket, priority, newOnly]) filter.addEventListener("change", update);
  document.getElementById("reset").addEventListener("click", () => {
    reset();
    query.focus();
  });

  function openLinkedEvent() {
    let id;
    try {
      id = decodeURIComponent(location.hash.slice(1));
    } catch {
      return;
    }
    const event = document.getElementById(id);
    if (!event?.classList.contains("event")) return;
    month = event.dataset.month;
    view = event.dataset.view === "excluded" ? "all" : event.dataset.view;
    choose(monthButtons, "monthSelect", month);
    choose(viewButtons, "viewSelect", view);
    reset();
    event.querySelector("details").open = true;
    event.scrollIntoView({ block: "start" });
  }

  choose(monthButtons, "monthSelect", month);
  choose(viewButtons, "viewSelect", view);
  update();
  openLinkedEvent();
  window.addEventListener("hashchange", openLinkedEvent);
})();
