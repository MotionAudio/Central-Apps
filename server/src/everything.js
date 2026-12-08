// Everything (Account → Everything): direct downloads of every file Motion Audio keeps on GitHub, for the website's
// owner, its admins (ADMIN_EMAILS) and anyone added in BUILDS_EMAILS or STAFF_EMAILS - after the sign-in code.
//   - every release of the private repo (central-native: the boards' and cases' order files, the pedal's SD cards, the
//     Control Box's software, the boxes' firmware, the Central Burner, Motion Studio) and of the public one
//     (Central-Apps: every app for every platform, the sound libraries, Central Tracks)
//   - the manuals, guides and drawings kept in the repos (DOCS below)
// The list comes from the GitHub API (GITHUB_TOKEN, the same token burn.js uses, reads the private repo) and is kept
// a minute. A download is a link from us: the private repo's files go through GitHub's own short signed link (we ask
// for it, then send the browser there), so nothing is public and nobody sees a GitHub page.
import { isOwner, isAdmin } from "./auth.js";
import { requireStep } from "./signin.js";

function bad(msg, status = 400) { const e = new Error(msg); e.status = status; return e; }
const API = () => (process.env.EVERYTHING_GITHUB_API || process.env.BURN_GITHUB_API || "https://api.github.com").replace(/\/+$/, "");
export const REPOS = () => [
  { id: "private", repo: process.env.BURN_REPO || "motionaudioorg-web/central-native", name: "Motion Audio hardware and pedal software (private)" },
  { id: "public", repo: process.env.CC_UPDATE_REPO || "motionaudioorg-web/Central-Apps", name: "The apps and the website (public)" },
];
// what each release is, by its tag
const GROUPS = [
  { id: "boards", name: "Boards and cases (order files, 3D models, manuals)", test: /^boards-/ },
  { id: "pedal", name: "Central Pedal software and SD cards", test: /^pedal-v/ },
  { id: "io", name: "Control Box software (Central I/O)", test: /^io-v/ },
  { id: "boxes", name: "Input and Output box firmware", test: /^(input|output)-v/ },
  { id: "burner", name: "Central Burner", test: /^central-burner-v/ },
  { id: "studio", name: "Motion Studio", test: /^motion-studio-v/ },
  { id: "apps", name: "The apps (every platform)", test: /^v\d/ },
  { id: "sounds", name: "Sound libraries and Central Tracks", test: /^(libraries|central-tracks)$/ },
  { id: "other", name: "Everything else", test: /./ },
];
// the manuals, guides and drawings in the repos (repo id, path, what it is); folders list every file in them
export const DOCS = [
  ["private", "docs/PAD-PEDAL.md", "Central Pad Pedal: the guide (parts, wiring, case, SD card)"],
  ["private", "hardware/pad-pedal/wiring/pad-pedal-wiring.pdf", "Central Pad Pedal: the wiring diagram (PDF)"],
  ["private", "hardware/pad-pedal/case/stl/", "Central Pad Pedal: the case to print (STL)"],
  ["private", "hardware/pedal/docs/", "Central Pedal rev E: start here, ordering and assembly"],
  ["private", "hardware/pedal/README.md", "Central Pedal rev E: the boards and case"],
  ["private", "hardware/pad-pedal/renders/", "Central Pad Pedal: the pictures"],
  ["private", "central-io/README.md", "Central I/O: start here"],
  ["private", "central-io/docs/manuals/", "Central I/O: the manuals"],
  ["private", "central-io/docs/SPECS.md", "Central I/O: the specs"],
  ["private", "central-io/docs/PRODUCTS.md", "Central I/O: the products"],
  ["private", "central-io/renders/", "Central I/O: the pictures"],
  ["private", "central-io/hardware/DESIGN.md", "Central I/O: how the boxes are designed"],
  ["private", "central-io/hardware/controller/BOARDS-PLAN.md", "Control Box: the boards"],
  ["private", "central-io/hardware/controller/circuits.pdf", "Control Box: the circuits (PDF)"],
  ["private", "central-io/hardware/controller/bom-rack.csv", "Control Box: parts list, rack version"],
  ["private", "central-io/hardware/controller/bom-standalone.csv", "Control Box: parts list, standalone version"],
  ["private", "hardware/input-box/README.md", "Input Box: start here"],
  ["private", "hardware/input-box/docs/", "Input Box: its documents"],
  ["private", "central-io/hardware/output8/README.md", "Output Box: start here"],
  ["private", "central-io/hardware/output8/ASSEMBLY.md", "Output Box: assembly"],
  ["private", "apps/burner/README.md", "Central Burner: how to use it"],
  ["private", "docs/ARCHITECTURE.md", "The native software: how it's built"],
  ["private", "docs/PROTOCOL.md", "The link between the programs"],
  ["private", "motion-studio/README.md", "Motion Studio: about it"],
  ["private", "README.md", "The private repo: what's where"],
  ["public", "README.md", "The public repo: what's where"],
  ["public", "INSTALL.md", "Installing the apps"],
  ["public", "release-notes/", "Release notes"],
];

export function canSee(user) {
  if (!user || user.email_confirmed === false) return false;
  const extra = [process.env.BUILDS_EMAILS, process.env.STAFF_EMAILS].join(",").split(",").map((s) => s.trim().toLowerCase()).filter(Boolean);
  return isOwner(user) || isAdmin(user) || extra.includes(String(user.email || "").toLowerCase());
}
async function gate(req) {
  if (!canSee(req.user)) throw bad("Only the website's owner and staff can see this.", 403);
  await requireStep(req);
}
function headers(accept) {
  const h = { Accept: accept || "application/vnd.github+json", "User-Agent": "motion-audio-website", "X-GitHub-Api-Version": "2022-11-28" };
  const t = process.env.GITHUB_TOKEN || process.env.BURN_GITHUB_TOKEN;
  if (t) h.Authorization = "Bearer " + t;
  return h;
}
const repoOf = (id) => { const r = REPOS().find((x) => x.id === id); if (!r) throw bad("No such repo."); return r; };
async function gh(path, accept, redirect) {
  const r = await fetch(API() + path, { headers: headers(accept), redirect: redirect || "follow", signal: AbortSignal.timeout(20000) }).catch((e) => ({ ok: false, status: 0, why: e.message }));
  if (r.status === 401 || r.status === 404) throw bad("GitHub didn't let the website read that. Check GITHUB_TOKEN on Render can read both repos.", 502);
  return r;
}

let cache = { at: 0, data: null };
async function list() {
  if (cache.data && Date.now() - cache.at < 60e3) return cache.data;
  const repos = [];
  for (const r of REPOS()) {
    const out = { id: r.id, repo: r.repo, url: `https://github.com/${r.repo}`, name: r.name, error: null, groups: [], docs: [] };
    try {
      const rels = [];
      for (let page = 1; page <= 3; page++) {
        const res = await gh(`/repos/${r.repo}/releases?per_page=100&page=${page}`);
        if (!res.ok) throw bad("GitHub didn't answer (" + (res.status || res.why) + ").", 502);
        const got = await res.json();
        rels.push(...got);
        if (got.length < 100) break;
      }
      const byGroup = new Map(GROUPS.map((g) => [g.id, []]));
      for (const rel of rels.filter((x) => !x.draft).sort((a, b) => String(b.published_at || b.created_at).localeCompare(String(a.published_at || a.created_at)))) {
        const g = GROUPS.find((x) => x.test.test(rel.tag_name)) || GROUPS[GROUPS.length - 1];
        byGroup.get(g.id).push({ tag: rel.tag_name, title: rel.name || rel.tag_name, at: rel.published_at || rel.created_at, pre: !!rel.prerelease,
          files: (rel.assets || []).map((a) => ({ id: a.id, name: a.name, bytes: a.size })) });
      }
      out.groups = GROUPS.map((g) => ({ id: g.id, name: g.name, releases: byGroup.get(g.id) })).filter((g) => g.releases.length);
      for (const [, path, what] of DOCS.filter((d) => d[0] === r.id)) {
        if (path.endsWith("/")) {
          // (a folder that isn't there - moved or not made yet - is left off, not an error)
          const res = await gh(`/repos/${r.repo}/contents/${path.slice(0, -1)}`).catch(() => null);
          if (!res || !res.ok) continue;
          const files = (await res.json()).filter((f) => f.type === "file").map((f) => ({ path: f.path, name: f.name, bytes: f.size }));
          if (files.length) out.docs.push({ what, files });
        } else {
          out.docs.push({ what, files: [{ path, name: path.split("/").pop(), bytes: null }] });
        }
      }
    } catch (e) { out.error = e.message; }
    repos.push(out);
  }
  cache = { at: Date.now(), data: { repos } };
  return cache.data;
}

export function routes(api, { wrap, requireUser }) {
  api.get("/admin/everything", requireUser, wrap(async (req, res) => {
    await gate(req);
    if (req.query.fresh) cache = { at: 0, data: null };
    res.json(await list());
  }));
  // a release file: the browser goes on to GitHub's own link for it (private: a short signed one)
  api.get("/admin/everything/file", requireUser, wrap(async (req, res) => {
    await gate(req);
    const r = repoOf(String(req.query.repo || "")), id = Number(req.query.id);
    if (!Number.isInteger(id) || id <= 0) throw bad("Which file?");
    const meta = await gh(`/repos/${r.repo}/releases/assets/${id}`);
    if (!meta.ok) throw bad("GitHub didn't answer (" + (meta.status || meta.why) + ").", 502);
    const a = await meta.json();
    let url = a.browser_download_url;
    if (r.id === "private" || !url) {
      const go = await gh(`/repos/${r.repo}/releases/assets/${id}`, "application/octet-stream", "manual");
      url = go.headers && go.headers.get("location");
      if (!url) throw bad("GitHub didn't give a link for that file. Try again in a minute.", 502);
    }
    res.json({ url, name: a.name, bytes: a.size });
  }));
  // a document from the repo itself (a manual, a drawing, an STL), sent from here with its name
  api.get("/admin/everything/doc", requireUser, wrap(async (req, res) => {
    await gate(req);
    const r = repoOf(String(req.query.repo || "")), path = String(req.query.path || "");
    if (!path || path.includes("..") || path.startsWith("/")) throw bad("Which file?");
    if (!DOCS.some(([rid, p]) => rid === r.id && (p === path || (p.endsWith("/") && path.startsWith(p) && !path.slice(p.length).includes("/"))))) throw bad("That file isn't on the list.", 403);
    const got = await gh(`/repos/${r.repo}/contents/${path.split("/").map(encodeURIComponent).join("/")}`, "application/vnd.github.raw");
    if (!got.ok) throw bad("GitHub didn't answer (" + (got.status || got.why) + ").", 502);
    const name = path.split("/").pop().replace(/[^\w.+-]+/g, "-");
    res.setHeader("Content-Type", got.headers.get("content-type") || "application/octet-stream");
    res.setHeader("Content-Disposition", `attachment; filename="${name}"`);
    res.setHeader("Cache-Control", "private, no-store");
    res.send(Buffer.from(await got.arrayBuffer()));
  }));
}
