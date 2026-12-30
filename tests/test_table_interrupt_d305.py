"""The Cloud reader keeps an interrupted move separate from normal waiting."""

import shutil
import subprocess

import pytest

from tests.test_table_page import TABLE_PAGE, _page_function

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="Node runs the Table script")


def test_interruption_blocks_retry_and_chat_prompt_until_review() -> None:
    html = TABLE_PAGE.read_text(encoding="utf-8")
    busy = html[html.index("  function busy(") : html.index("  function cloudWait(")]
    code = busy + "\n".join(_page_function(html, name) + "\n  }" for name in ("cloudWait", "sentWait"))
    subprocess.run(
        [
            "node",
            "-e",
            code
            + """
const assert = require("node:assert/strict");
globalThis.pantheonCloud = true;
let sentAt = null, away = null, sentMsg = null;
const blowsLate = () => false;
const screen = {check_move:true, in_progress:false};
assert.ok(busy());
for (const details of [{}, {in_progress:true}, {preview:{}}, {note:"Wait"}]) {
  Object.assign(screen, details);
  for (sentMsg of [null, "Pantheon feedback: note", "Pantheon move: wait"]) {
    assert.match(sentWait(), /check.*move/i);
    assert.doesNotMatch(sentWait(), /Continue my turn|Saving|writing/i);
  }
}
delete screen.check_move;
assert.equal(busy(), false);
screen.note = screen.preview = null;
assert.match(sentWait(), /Continue my turn/);
globalThis.pantheonCloud = false;
const settingSent = () => false, moving = () => false, sentSince = Date.now(), WRITING_MS = 10000;
assert.doesNotMatch(sentWait(), /ChatGPT/);
""",
        ],
        check=True,
        timeout=10,
    )


def test_stalled_poll_retries_without_losing_the_interruption() -> None:
    subprocess.run(
        [
            "node",
            "-e",
            """
const assert = require("node:assert/strict");
global.window = global;
const banner = {style:{}, setAttribute(){}};
global.document = {body:{prepend(){}}, createElement:()=>banner};
let tick, expiry, hung=false, interrupted=true, requests=[];
global.setTimeout = fn => {tick=fn};
AbortSignal.timeout = ms => {
  assert.equal(ms, 10000);
  expiry = new AbortController();
  return expiry.signal;
};
global.fetch = async (url, opts) => {
  assert.equal(url,"/screen");
  requests.push(opts.headers["If-None-Match"]);
  if (hung) return new Promise((resolve,reject) => {
    opts.signal?.addEventListener("abort",()=>reject(Error("timeout")));
  });
  return {ok:true,headers:{get:()=>interrupted?"first":"second"},
          json:async()=>({version:1,check_move:interrupted})};
};
eval(require("node:fs").readFileSync("scripts/cloud_table.js","utf8"));
(async()=>{
  const doc=(await claude.use("db")).doc("game/screen"), seen=[];
  const stop=doc.onSnapshot(s=>seen.push(s.data().check_move));
  await new Promise(resolve=>setImmediate(resolve));
  assert.match(banner.textContent,/interrupted/i);
  hung=true;
  const stalled=tick();
  assert.ok(expiry);
  expiry.abort();
  await stalled;
  assert.match(banner.textContent,/interrupted/i);
  assert.match(banner.textContent,/reconnecting/i);
  hung=interrupted=false;
  await tick();
  assert.equal(banner.hidden,true);
  assert.deepEqual(seen,[true,false]);
  assert.deepEqual(requests,[undefined,"first",undefined]);
  stop();
})().catch(e=>{console.error(e);process.exit(1)});
""",
        ],
        check=True,
        timeout=10,
    )
