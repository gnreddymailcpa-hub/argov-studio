// Offline evaluation only. Inputs are task IDs, never a workbook or an objective.
import {createInterface} from 'node:readline'
import {createHash} from 'node:crypto'
import {readFileSync} from 'node:fs'
import {getLlama,LlamaChatSession} from 'node-llama-cpp'
const path=process.argv[2];
if(createHash('sha256').update(readFileSync(path)).digest('hex')!=='6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e')throw Error('Wrong Qwen2.5-1.5B-Instruct weights')
const llama=await getLlama({gpu:false,build:'never'})
const model=await llama.loadModel({modelPath:path})
const context=await model.createContext({contextSize:1024,threads:2})
const seq=context.getSequence()
for await(const line of createInterface({input:process.stdin})){
 const {required,optional}=JSON.parse(line)
 const task=required.at(-1),review=required.length>1
 const possible=optional.length?[required,['population',...required],...(review?[['quality','population',task]]:[])]:[required]
 const grammar=await llama.createGrammar({grammar:'root ::= '+possible.map(plan=>JSON.stringify(JSON.stringify({plan}))).join(' | ')})
 await seq.clearHistory()
 const s=new LlamaChatSession({contextSequence:seq,systemPrompt:'Plan a clinical safety review. Return only JSON object with key plan: include every required ID exactly once, optional IDs only if useful, no others. Order prerequisite checks before dependent analysis.'})
 const start=Date.now()
 const output=await s.prompt(JSON.stringify({required,optional}),{grammar,maxTokens:64,temperature:0})
 console.log(output)
 s.dispose({disposeSequence:false})
}
