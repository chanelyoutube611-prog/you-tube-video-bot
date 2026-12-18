import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";

const navSource = fs.readFileSync(
  path.resolve("src/navigation.ts"),
  "utf-8"
);
const appSource = fs.readFileSync(
  path.resolve("src/App.tsx"),
  "utf-8"
);

test("navigation defines all 16 required studio dashboard pages", () => {
  const expectedIds = [
    "overview",
    "radar",
    "research",
    "scripts",
    "references",
    "production",
    "narration",
    "shorts",
    "thumbnails",
    "assets",
    "publishing",
    "analytics",
    "agents",
    "resources",
    "system",
    "backtesting",
    "prompt-studio",
  ];
  for (const id of expectedIds) {
    assert.match(navSource, new RegExp(`id:\\s*"${id}"`), `Missing page id: ${id}`);
    assert.match(
      appSource,
      new RegExp(`activePage\\s*===\\s*"${id}"`),
      `App.tsx does not route page id: ${id}`
    );
  }
});

test("workflow strip defines all 16 sequential YouTube production stages", () => {
  const stages = [
    "Research",
    "Niche Selection",
    "Topic Selection",
    "Script Generation",
    "Fact Checking",
    "Storyboard",
    "Asset Selection",
    "Narration",
    "Editing",
    "Rendering",
    "Quality Assurance",
    "Shorts Generation",
    "Thumbnail",
    "SEO Metadata",
    "Human Approval",
    "Publishing",
  ];
  for (const stage of stages) {
    assert.ok(navSource.includes(`"${stage}"`), `Missing workflow stage: ${stage}`);
  }
});
