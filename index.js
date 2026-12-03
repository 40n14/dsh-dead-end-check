// DeepSeek Harness plugin: offers the dead-end-check skill that ships inside this package.
// The skill folder (skill/dead-end-check) is the same as the GitHub edition; the model gets
// its directory as the skill's base, so the script path in SKILL.md resolves there.
import { readFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";

const SKILL_DIR = fileURLToPath(new URL("./skill/dead-end-check/", import.meta.url));
const SKILL_FILE = new URL("./skill/dead-end-check/SKILL.md", import.meta.url);
const PROVIDER_NAME = "dead-end-check";
const RANK = 600; // same rank as DSH's own bundled skills: a copy the user keeps in a skills folder wins

function split(text) {
	const m = /^---\r?\n([\s\S]*?)\r?\n---\r?\n?/.exec(text);
	const head = m ? m[1] : "";
	const field = (key) => {
		const line = new RegExp("^" + key + ":\s*(.*)$", "m").exec(head);
		return line ? line[1].trim().replace(/^["']|["']$/g, "") : "";
	};
	return { name: field("name"), description: field("description"), body: m ? text.slice(m[0].length) : text };
}

async function load() {
	const parts = split(await readFile(SKILL_FILE, "utf8"));
	return {
		name: parts.name,
		description: parts.description,
		invocation: { modelInvocable: true, userInvocable: true },
		provider: PROVIDER_NAME,
		source: "plugin",
		resourceBase: { kind: "directory", path: SKILL_DIR },
		body: parts.body,
	};
}

const provider = {
	name: PROVIDER_NAME,
	async list() {
		const s = await load();
		return [{ name: s.name, description: s.description, invocation: s.invocation, provider: s.provider,
			source: s.source, resourceBase: s.resourceBase, rank: RANK, locator: SKILL_FILE }];
	},
	async get() {
		const s = await load();
		return { name: s.name, description: s.description, invocation: s.invocation, provider: s.provider,
			source: s.source, resourceBase: s.resourceBase, content: s.body };
	},
};

export const name = "dead-end-check";
export const inject = ["skills"];

export function apply(ctx) {
	ctx.skills.registerProvider(() => provider);
}
