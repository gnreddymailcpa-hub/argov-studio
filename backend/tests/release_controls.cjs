// Run with esbuild, react and react-dom on NODE_PATH. No browser or remote providers.
const assert = require("node:assert/strict");
const React = require("react");
const {renderToStaticMarkup} = require("react-dom/server");
const {buildSync} = require("esbuild");
const out = buildSync({entryPoints:[__dirname+"/../../frontend/src/pages/Releases.jsx"],
  jsx:"automatic", bundle:true, platform:"node", external:["react"], write:false});
const target={};
new Function("module","require",out.outputFiles[0].text)(target,require);
const {ReleasePanel,measurements} = target.exports;
const pin={agent:"invoice",version:4,snapshot:"abc",prompt:"digest-one",skills:"digest-two"};
const agents=[{name:"Invoice agent",pin,digest:"def"}];
const profile={id:"test",provider:"Synthetic",model:"Example",releaseVersion:"v1",region:"Local"};
const baseline={score:92,calibration:3,groups:[{label:"X",score:82},{label:"Y",score:99}]};
const active={pins:[pin],profile,baseline,threshold:4,category:"predictive",evaluator:"fixture",cohort:"demo"};
const pending={kind:"rollback",candidate:active,requester:"First"};
const render=(control,independent=false)=>renderToStaticMarkup(React.createElement(ReleasePanel,
  {data:{agents,profiles:[profile],control,independent}}));
const form=new URLSearchParams("score=92&calibration=3&group=X&groupScore=82&group=Y&groupScore=99");
assert.deepEqual(measurements(form),baseline);
assert.match(render({}),/Submit for independent review/);
const paused=render({active,blocked:true,previous:active});
for(const label of ["Model calls paused","Request rollback","Record a drift review","digest-one","digest-two","Calibration error"]) {
  assert.ok(paused.includes(label),label);
}
assert.doesNotMatch(render({pending}),/Approve and activate/);
assert.match(render({pending},true),/Approve and activate/);
assert.doesNotMatch(render({pending},true),/Submit for independent review/);
console.log("Release forms, lineage, drift and independent rollback controls PASS");
