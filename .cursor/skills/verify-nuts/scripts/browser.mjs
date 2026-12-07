import { chromium } from "playwright";
import fs from "fs";
import net from "net";
import path from "path";
import { fileURLToPath } from "url";
import { spawn } from "child_process";

const scriptPath = fileURLToPath(import.meta.url);
const skillRoot = path.resolve(path.dirname(scriptPath), "..");
const runDir = path.join(skillRoot, ".run");
const portPath = path.join(runDir, "browser.port");
const pidPath = path.join(runDir, "browser.pid");

function usage() {
  console.error(`usage:
  node .cursor/skills/verify-nuts/scripts/browser.mjs open <url>
  node .cursor/skills/verify-nuts/scripts/browser.mjs fill --selector <css> --value <text>
  node .cursor/skills/verify-nuts/scripts/browser.mjs click --selector <css>
  node .cursor/skills/verify-nuts/scripts/browser.mjs click --role <role> --name <accessible-name>
  node .cursor/skills/verify-nuts/scripts/browser.mjs wait-text <text>
  node .cursor/skills/verify-nuts/scripts/browser.mjs screenshot --path <file>
  node .cursor/skills/verify-nuts/scripts/browser.mjs text --path <file>
  node .cursor/skills/verify-nuts/scripts/browser.mjs save-token
  node .cursor/skills/verify-nuts/scripts/browser.mjs capture --text <file> --screenshot <file> [--click <css>]`);
  process.exit(2);
}

function argValue(flag) {
  const index = process.argv.indexOf(flag);
  if (index === -1 || !process.argv[index + 1]) {
    usage();
  }
  return process.argv[index + 1];
}

function requestFromArgv(argv) {
  const command = argv[2];
  if (!command || command === "serve") {
    usage();
  }
  if (command === "open") {
    if (!argv[3]) usage();
    return { command, url: argv[3] };
  }
  if (command === "fill") {
    return { command, selector: argValue("--selector"), value: argValue("--value") };
  }
  if (command === "click") {
    if (argv.includes("--selector")) {
      return { command, selector: argValue("--selector") };
    }
    if (argv.includes("--role")) {
      return { command, role: argValue("--role"), name: argValue("--name") };
    }
    usage();
  }
  if (command === "wait-text") {
    if (!argv[3]) usage();
    return { command, text: argv[3] };
  }
  if (command === "screenshot" || command === "text") {
    return { command, path: path.resolve(argValue("--path")) };
  }
  if (command === "capture") {
    return {
      command,
      text: path.resolve(argValue("--text")),
      screenshot: path.resolve(argValue("--screenshot")),
      click: argv.includes("--click") ? argValue("--click") : "",
    };
  }
  if (command === "save-token") {
    return { command };
  }
  usage();
}

function cssAttr(value) {
  return String(value).replace(/\\/g, "\\\\").replace(/"/g, '\\"');
}

async function fillControl(locator, value) {
  const tag = await locator.evaluate((el) => el.tagName.toLowerCase());
  if (tag !== "select") {
    await locator.fill(value);
    return;
  }
  const options = await locator.locator("option").evaluateAll((nodes) =>
    nodes.map((node) => ({
      value: node.value,
      label: node.label,
      text: (node.textContent || "").replace(/\s+/g, " ").trim(),
    })),
  );
  const wanted = String(value).replace(/\s+/g, " ").trim();
  const labelMatches = options.filter(
    (option) => option.text === wanted || option.label.replace(/\s+/g, " ").trim() === wanted,
  );
  if (labelMatches.length === 1) {
    await locator.selectOption({ label: labelMatches[0].label });
    return;
  }
  if (labelMatches.length > 1) {
    throw new Error(`select value ${JSON.stringify(value)} matches ${labelMatches.length} labels`);
  }
  const valueMatches = options.filter((option) => option.value === value);
  if (valueMatches.length === 1) {
    await locator.selectOption({ value });
    return;
  }
  const visible = options.map((option) => option.text).filter(Boolean);
  throw new Error(`no select option for ${JSON.stringify(value)}; options: ${visible.join(", ")}`);
}

async function clickControl(page, selector) {
  const locator = page.locator(selector);
  const target = await locator.evaluate((el) => {
    const tag = el.tagName.toLowerCase();
    const type = (el.getAttribute("type") || "").toLowerCase();
    if (tag !== "input" || (type !== "checkbox" && type !== "radio")) {
      return { checkable: false };
    }
    const id = el.id || "";
    const forLabel = id ? document.querySelector(`label[for="${CSS.escape(id)}"]`) : null;
    const parentLabel = el.closest("label");
    const label = forLabel || parentLabel;
    if (!label) {
      return { checkable: true, label: false };
    }
    const rect = label.getBoundingClientRect();
    return {
      checkable: true,
      label: true,
      id,
      forLabel: Boolean(forLabel),
      width: rect.width,
      height: rect.height,
    };
  });
  if (!target.checkable) {
    await locator.click();
    return;
  }
  // Bootstrap Vue paints the box on the label ::before and gives that indicator
  // pointer-events: none. The input sits under the custom-control box (z-index: -1),
  // so a click on the input or the indicator hits the wrapper. The label text is the
  // control a user actually activates.
  if (target.label && target.width >= 2 && target.height >= 2) {
    const label = target.forLabel
      ? page.locator(`label[for="${cssAttr(target.id)}"]`)
      : locator.locator("xpath=ancestor::label[1]");
    const x = Math.min(8, Math.max(1, target.width / 2));
    const y = Math.max(1, Math.min(target.height / 2, target.height - 1));
    await label.click({ position: { x, y } });
    return;
  }
  await locator.evaluate((el) => el.click());
}

async function handle(page, request) {
  if (request.command === "open") {
    await page.goto(request.url, { waitUntil: "domcontentloaded" });
  } else if (request.command === "fill") {
    await fillControl(page.locator(request.selector), request.value);
  } else if (request.command === "click") {
    if (request.selector) {
      await clickControl(page, request.selector);
    } else {
      await page.getByRole(request.role, { name: request.name, exact: true }).click();
    }
  } else if (request.command === "wait-text") {
    await page.getByText(request.text, { exact: false }).first().waitFor();
  } else if (request.command === "screenshot") {
    fs.mkdirSync(path.dirname(request.path), { recursive: true });
    await page.screenshot({ path: request.path, fullPage: true });
  } else if (request.command === "text") {
    fs.mkdirSync(path.dirname(request.path), { recursive: true });
    fs.writeFileSync(request.path, await page.locator("body").innerText());
  } else if (request.command === "capture") {
    if (request.click) {
      await page.locator(request.click).click();
    }
    fs.mkdirSync(path.dirname(request.text), { recursive: true });
    fs.mkdirSync(path.dirname(request.screenshot), { recursive: true });
    fs.writeFileSync(request.text, await page.locator("body").innerText());
    await page.screenshot({ path: request.screenshot, fullPage: true });
  } else if (request.command === "save-token") {
    const token = await page.evaluate(() => localStorage.getItem("yufuquant:auth-token") || "");
    if (!token) {
      throw new Error("no yufuquant:auth-token in localStorage");
    }
    fs.writeFileSync(path.join(runDir, "token"), token);
  } else {
    throw new Error(`unknown command ${request.command}`);
  }
  return { url: page.url() };
}

async function serve() {
  fs.mkdirSync(runDir, { recursive: true });
  const launchOptions = { headless: true, args: ["--no-sandbox"] };
  let browser;
  try {
    browser = await chromium.launch(launchOptions);
  } catch (error) {
    browser = await chromium.launch({ ...launchOptions, channel: "chrome" });
    console.error(`bundled Chromium failed (${error.message.split("\n")[0]}); using Chrome channel`);
  }
  const context = await browser.newContext({ viewport: { width: 1280, height: 800 } });
  const page = await context.newPage();
  page.setDefaultTimeout(20000);
  const server = net.createServer((socket) => {
    let buffer = "";
    socket.on("data", async (chunk) => {
      buffer += chunk.toString();
      if (!buffer.includes("\n")) {
        return;
      }
      const line = buffer.split("\n")[0];
      try {
        const result = await handle(page, JSON.parse(line));
        socket.end(`${JSON.stringify({ ok: true, ...result })}\n`);
      } catch (error) {
        socket.end(`${JSON.stringify({ ok: false, error: error.message })}\n`);
      }
    });
  });
  await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
  const address = server.address();
  fs.writeFileSync(portPath, String(address.port));
  fs.writeFileSync(pidPath, String(process.pid));
  await new Promise(() => {});
}

function portIsLive(port) {
  return new Promise((resolve) => {
    const socket = net.connect({ host: "127.0.0.1", port }, () => {
      socket.end();
      resolve(true);
    });
    socket.on("error", () => resolve(false));
  });
}

async function ensureServer() {
  fs.mkdirSync(runDir, { recursive: true });
  if (fs.existsSync(portPath)) {
    const port = Number(fs.readFileSync(portPath, "utf8").trim());
    if (port && (await portIsLive(port))) {
      return port;
    }
  }
  const child = spawn(process.execPath, [scriptPath, "serve"], {
    detached: true,
    stdio: "ignore",
  });
  child.unref();
  const deadline = Date.now() + 20000;
  while (Date.now() < deadline) {
    if (fs.existsSync(portPath)) {
      const port = Number(fs.readFileSync(portPath, "utf8").trim());
      if (port && (await portIsLive(port))) {
        return port;
      }
    }
    await new Promise((resolve) => setTimeout(resolve, 200));
  }
  throw new Error("browser server did not start");
}

function send(port, request) {
  return new Promise((resolve, reject) => {
    const socket = net.connect({ host: "127.0.0.1", port }, () => {
      socket.write(`${JSON.stringify(request)}\n`);
    });
    let buffer = "";
    socket.on("data", (chunk) => {
      buffer += chunk.toString();
    });
    socket.on("end", () => {
      const response = JSON.parse(buffer);
      if (!response.ok) {
        reject(new Error(response.error));
        return;
      }
      resolve(response);
    });
    socket.on("error", reject);
  });
}

if (process.argv[2] === "serve") {
  await serve();
} else {
  const request = requestFromArgv(process.argv);
  const port = await ensureServer();
  const response = await send(port, request);
  if (request.command === "save-token") {
    console.log("token saved to .run/token");
  }
  if (request.command === "text" || request.command === "screenshot") {
    console.log(request.path);
  }
  if (request.command === "capture") {
    console.log(request.text);
    console.log(request.screenshot);
  }
  console.log(response.url);
}
