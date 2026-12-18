const assert=require('node:assert/strict')
const vm=require('node:vm')
const source=require('node:fs').readFileSync(require('node:path').join(__dirname,'../studio_ui/discovery.js'),'utf8')
const rank=vm.runInNewContext(source+';discoveryRank')
const pool=[
 {kind:'Agent',name:'Support',description:'Returns'},
 {kind:'Agent',name:'Refunds',private:'password'},
 {kind:'Agent',name:'Returns email'},
 {kind:'Dataset',name:'Returns',rows:['medical']},
 {kind:'Workflow',name:'Sales',input:'refund'}
]
assert.deepEqual(Array.from(rank('refund email',pool),x=>x.name),['Returns email','Refunds','Returns'])
for(const q of ['password','medical','the and','sale',''])assert.equal(rank(q,pool).length,0)
assert.equal(rank('ＡＶＥＲＡＧＥ',[{kind:'Tool',name:'Mean'}]).length,1)
console.log('Ranking, per-kind limit, whole words, aliases and excluded fields passed')
