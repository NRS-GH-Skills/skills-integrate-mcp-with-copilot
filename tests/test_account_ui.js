const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { join } = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

const script = readFileSync(join(__dirname, "../src/static/app.js"), "utf8");

async function setup(session) {
  const elements = {};
  const ids = [
    "activities-list", "activity", "signup-form", "message", "account-button",
    "account-panel", "open-login", "logout", "login-dialog", "login-form",
    "login-error", "cancel-login", "username", "password",
  ];
  for (const id of ids) {
    const classes = new Set();
    elements[id] = {
      value: "",
      title: id === "account-button" ? "Teacher account" : "",
      attributes: {},
      events: {},
      classList: {
        add: (name) => classes.add(name),
        remove: (name) => classes.delete(name),
        toggle: (name, force) => {
          const enabled = force === undefined ? !classes.has(name) : force;
          if (enabled) classes.add(name);
          else classes.delete(name);
          return enabled;
        },
      },
      setAttribute(name, value) { this.attributes[name] = value; },
      addEventListener(name, callback) { this.events[name] = callback; },
      appendChild() {},
      showModal() {},
      close() {},
      reset() {},
    };
  }
  const document = {
    getElementById: (id) => elements[id],
    createElement: () => ({}),
    querySelectorAll: () => [],
    addEventListener: (_, callback) => callback(),
  };
  const fetch = async (path) => {
    if (path === "/auth/session") {
      return { ok: !!session, status: session ? 200 : 401, json: async () => session };
    }
    if (path === "/auth/login") {
      return { ok: true, json: async () => ({ username: elements.username.value }) };
    }
    if (path === "/auth/logout") return { ok: true };
    if (path === "/activities") return { ok: true, json: async () => ({}) };
    throw new Error(`Unexpected request: ${path}`);
  };
  vm.runInNewContext(script, { document, fetch, console, setTimeout });
  await new Promise(setImmediate);
  return elements;
}

test("shows the authenticated identifier after login and clears it on logout", async () => {
  const elements = await setup(null);
  const button = elements["account-button"];
  assert.equal(button.title, "Teacher account");
  elements.username.value = "teacher@example.com";
  await elements["login-form"].events.submit({ preventDefault() {} });
  assert.equal(button.title, "Teacher account: teacher@example.com");
  assert.equal(button.attributes["aria-label"], button.title);
  await elements.logout.events.click();
  assert.equal(button.title, "Teacher account");
  assert.equal(button.attributes["aria-label"], button.title);
});

test("restores the authenticated identifier when the page loads", async () => {
  const elements = await setup({ authenticated: true, username: "teacher@example.com" });
  assert.equal(elements["account-button"].title, "Teacher account: teacher@example.com");
});
