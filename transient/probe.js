const phase = "__LANG__";
window.addEventListener("DOMContentLoaded", async () => {
  const log = (action) =>
    window.__TAURI_INTERNALS__.invoke("lab_probe", { action });
  const wait = (fn, name) =>
    new Promise((res, rej) => {
      const observer = new MutationObserver(check);
      const timeout = setTimeout(() => {
        observer.disconnect();
        rej(new Error(name + " " + document.body.textContent.slice(-350)));
      }, 20500);
      function check() {
        const value = fn();
        if (value) {
          observer.disconnect();
          clearTimeout(timeout);
          res(value);
        }
      }
      observer.observe(document, {
        subtree: true,
        childList: true,
        characterData: true,
        attributes: true,
      });
      check();
    });
  const tracker = new MutationObserver(() =>
    log("content " + document.body.textContent.slice(-180)),
  );
  tracker.observe(document, {
    subtree: true,
    childList: true,
    characterData: true,
  });
  const button = (t) =>
    Array.from(document.querySelectorAll("button")).find(
      (b) => b.textContent.trim() === t || b.getAttribute("aria-label") === t,
    );
  try {
    const input = await wait(
      () => document.querySelector('input[placeholder*="Search"]'),
      "input",
    );
    input.focus();
    Object.getOwnPropertyDescriptor(
      HTMLInputElement.prototype,
      "value",
    ).set.call(input, " release ");
    input.dispatchEvent(new Event("input", { bubbles: true }));
    if (phase === "detail")
      (await wait(() => button("Deployment checklist"), "row")).click();
    for (const message of [
      "The request timed out.",
      "Authentication is temporarily unavailable.",
    ]) {
      const retry = await wait(
        () => document.body.textContent.includes(message) && button("Retry"),
        "Retry",
      );
      if (
        input.value !== " release " ||
        document.body.textContent.includes("SENSITIVE_FIXTURE")
      )
        throw new Error("Unexpected content");
      await log(
        phase + " " + message + " focus: " + document.activeElement.tagName,
      );
      if (
        message.startsWith("Authentication") &&
        (document.activeElement === document.body ||
          !document.activeElement.contains(retry))
      )
        throw new Error("lost focus before retry");
      retry.focus();
      retry.click();
    }
    await wait(
      () =>
        document.body.textContent.includes(
          phase === "detail" ? "Python 3.11" : "Deployment checklist",
        ),
      "success",
    );
    if (
      document.activeElement === document.body ||
      !document.activeElement.textContent.includes(
        phase === "detail" ? "Python 3.11" : "Deployment checklist",
      )
    )
      throw new Error("lost focus on success");
    await log("done " + phase + " focus: " + document.activeElement.tagName);
  } catch (e) {
    await log("failed " + e.message);
  }
});
