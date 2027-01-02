window.__language = "__LANG__";
window.addEventListener("DOMContentLoaded", async () => {
  const api = (cmd, args) => window.__TAURI_INTERNALS__.invoke(cmd, args);
  const log = (action) => api("lab_probe", { action });
  const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
  const wait = async (name, test) => {
    for (let i = 0; i < 90; i++) {
      const value = test();
      if (value) return value;
      await sleep(30);
    }
    throw new Error(
      name +
        " / focus " +
        document.activeElement?.tagName +
        " / " +
        document.body.innerText.slice(0, 150),
    );
  };
  const key = (target, key, extra = {}) => {
    const e = new KeyboardEvent("keydown", {
      key,
      code: key,
      bubbles: true,
      cancelable: true,
      ...extra,
    });
    if (extra.keyCode)
      Object.defineProperty(e, "keyCode", { value: extra.keyCode });
    if (
      e.isTrusted ||
      (extra.isComposing && !e.isComposing) ||
      (extra.keyCode && e.keyCode !== 229)
    )
      throw new Error("event mismatch");
    target.dispatchEvent(e);
  };
  const trigger = () => document.querySelector("button.scope-switcher");
  const field = () => document.querySelector('input[type="search"]');
  const items = () =>
    Array.from(document.querySelectorAll('[role="menuitemradio"]'));
  const find = (id) => items().find((item) => item.textContent.includes(id));
  const open = async () => {
    const entry = await wait("scope trigger", trigger);
    entry.focus();
    key(entry, "Enter");
    return await wait(
      "focused search",
      () =>
        field() &&
        document.activeElement === field() &&
        find("filler-48") &&
        field(),
    );
  };
  const search = async (input) => {
    const title = window.__language === "zh" ? "发布小组" : "Release team";
    Object.getOwnPropertyDescriptor(
      HTMLInputElement.prototype,
      "value",
    ).set.call(input, title);
    input.dispatchEvent(new Event("input", { bubbles: true }));
    await wait(
      "two same titles",
      () => items().length === 2 && find("match-one") && find("match-two"),
    );
  };
  try {
    await log(
      "begin " +
        window.__language +
        " synthetic DOM events " +
        navigator.userAgent,
    );
    const input = await open();
    await log("search focused, first page " + items().length);
    const partial = window.__language === "zh" ? "fa bu" : "rel";
    input.dispatchEvent(
      new CompositionEvent("compositionstart", { bubbles: true }),
    );
    Object.getOwnPropertyDescriptor(
      HTMLInputElement.prototype,
      "value",
    ).set.call(input, partial);
    input.dispatchEvent(new Event("input", { bubbles: true }));
    await sleep(500);
    key(input, "Escape", { isComposing: true });
    key(input, "Escape", { keyCode: 229 });
    await sleep(100);
    if (
      document.activeElement !== input ||
      field() !== input ||
      window.__selected
    )
      throw new Error("composition Escape dismissed the picker");
    input.dispatchEvent(
      new CompositionEvent("compositionend", { bubbles: true }),
    );
    await log("composition paused for 500ms, both Escape guards kept focus");
    await search(input);
    await log(
      "same title / " +
        items()
          .map((item) => item.textContent)
          .join(" / "),
    );
    key(input, "Enter", { isComposing: true });
    key(input, "Enter", { keyCode: 229 });
    await sleep(120);
    if (
      window.__selected ||
      !find("match-two") ||
      document.activeElement !== input
    )
      throw new Error("composition guard failed");
    await log("composing and keyCode 229 ignored");
    key(input, "ArrowDown");
    await wait(
      "first focused",
      () => document.activeElement === find("match-one"),
    );
    key(document.activeElement, "ArrowUp");
    await wait("back to input", () => document.activeElement === input);
    key(input, "ArrowDown");
    await wait(
      "first refocused",
      () => document.activeElement === find("match-one"),
    );
    key(document.activeElement, "ArrowDown");
    await wait(
      "second focused",
      () => document.activeElement === find("match-two"),
    );
    await log("focused " + document.activeElement.textContent);
    key(document.activeElement, "Enter");
    await wait("committed selection", () => window.__selected === "match-two");
    const next = await api("desktop_state");
    if (next.active.scope.scope_id !== "match-two")
      throw new Error("native selection mismatch");
    await log("selected " + next.active.scope.scope_id);
    await wait("menu closed", () => !field());
    const reopened = await open();
    await search(reopened);
    await wait(
      "checked selected item",
      () => find("match-two")?.getAttribute("aria-checked") === "true",
    );
    await log("match-two checked");
    key(reopened, "Enter");
    await wait("input chooses first", () => window.__selected === "match-one");
    const final = await api("desktop_state");
    if (final.active.scope.scope_id !== "match-one")
      throw new Error("field Enter selected the wrong item");
    await log("done Enter in search selected " + final.active.scope.scope_id);
  } catch (error) {
    await log("failed " + (error.message || JSON.stringify(error)));
  }
});
