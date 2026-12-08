import * as assert from "assert";

import { documentFormatSelectors, hasExtension, servedFormatExtensions } from "../extension/languageclientsmanger";

suite("documentFormatSelectors", () => {
  test("a selector for each extension of the Markdown format, in the folder", () => {
    assert.deepStrictEqual(
      documentFormatSelectors("/work/shop", [{ name: "markdown", extensions: ["md", "robot.md"] }]),
      [
        { scheme: "file", pattern: "/work/shop/**/*.md" },
        { scheme: "file", pattern: "/work/shop/**/*.robot.md" },
      ],
    );
  });

  test("no selector without a format", () => {
    assert.deepStrictEqual(documentFormatSelectors("/work/shop", []), []);
  });

  test("no selector for the formats the language server does not serve", () => {
    assert.deepStrictEqual(
      documentFormatSelectors("/work/shop", [
        { name: "robot", extensions: ["robot", "txt"] },
        { name: "json", extensions: ["rbt"] },
        { name: "rest", extensions: ["robot.rst"] },
        { name: "markdown", extensions: ["robot.md"] },
      ]),
      [{ scheme: "file", pattern: "/work/shop/**/*.robot.md" }],
    );
  });
});

suite("servedFormatExtensions", () => {
  test("the extensions of the Markdown format", () => {
    assert.deepStrictEqual(
      servedFormatExtensions([
        { name: "robot", extensions: ["robot"] },
        { name: "markdown", extensions: ["robot.md", "md"] },
      ]),
      ["robot.md", "md"],
    );
  });

  test("no extensions without a Markdown format", () => {
    assert.deepStrictEqual(
      servedFormatExtensions([
        { name: "robot", extensions: ["robot", "txt"] },
        { name: "rest", extensions: ["robot.rst"] },
      ]),
      [],
    );
  });
});

suite("hasExtension", () => {
  test("a Markdown suite matches robot.md, in any letter case", () => {
    assert.strictEqual(hasExtension("/work/shop/tests/shop.robot.md", ["robot.md"]), true);
    assert.strictEqual(hasExtension("/work/shop/tests/SHOP.ROBOT.MD", ["robot.md"]), true);
  });

  test("README.md does not match robot.md", () => {
    assert.strictEqual(hasExtension("/work/shop/README.md", ["robot.md"]), false);
  });

  test("a Markdown suite and README.md match md", () => {
    assert.strictEqual(hasExtension("/work/shop/tests/shop.robot.md", ["md"]), true);
    assert.strictEqual(hasExtension("/work/shop/README.md", ["md"]), true);
  });

  test("nothing matches without extensions", () => {
    assert.strictEqual(hasExtension("/work/shop/tests/shop.robot.md", []), false);
  });
});
