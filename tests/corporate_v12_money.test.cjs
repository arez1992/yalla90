const assert = require("node:assert/strict");
const test = require("node:test");

global.window = {};
require("../corporate/presentation.js");
require("../corporate/locale.js");
const {decimal, units} = window.YallaPresentation;

test("USD edits round-trip exactly to the existing micro-USD integer", () => {
  for (const amount of [0, 1, 10000, 15000000, 123456789, Number.MAX_SAFE_INTEGER]) {
    assert.equal(units(decimal(amount)), amount);
  }
  assert.equal(decimal(15000000), "15.00");
  assert.equal(units("٠٫٠٠٠٠٠١"), 1);
  assert.equal(units("۱۵٫۰۰"), 15000000);
});

test("money inputs reject fractional micro-dollars and unsafe or malformed amounts", () => {
  for (const invalid of ["", "-0.01", "0.0000001", "1e6", "1,000", "9007199254.740992"]) {
    assert.equal(units(invalid), null);
  }
  assert.equal(units(".01", 2), 1);
  assert.equal(units(".001", 2), null);
});

test("budget and approval labels have both RTL translations", () => {
  const {translate} = window.YallaLocale;
  for (const label of ["Budget controls", "Exact owner approvals", "No approvals pending", "Monthly limit (USD)"]) {
    assert.notEqual(translate(label, "ku"), label);
    assert.notEqual(translate(label, "ar"), label);
  }
  assert.equal(translate("OpenAI", "ku"), "OpenAI");
});
