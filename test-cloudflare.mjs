import test from 'node:test';
import assert from 'node:assert/strict';
import app,{save,validate} from './cloudflare.mjs';
const data={name:'Sample',email:'sample@example.org',phone:'+910000',concern:'General enquiry',message:'=1+1'};
test('validate before saving',async()=>{
  assert.deepEqual(validate(data),data);
  assert.equal(validate({...data,email:'invalid'}),undefined);
  assert.equal(validate({...data,message:'x'.repeat(1201)}),undefined);
  assert.equal((await app.fetch(new Request('https://example.org/api/enquiry'),{})).status,503);
  assert.equal((await app.fetch(new Request('https://example.org/api/enquiry',{method:'POST'}),{})).status,403);
});
test('private sheet, correct headers, raw cells and confirmed insert',async t=>{
  const info={capabilities:{canEdit:true},permissions:[{type:'user'}]};
  const header={values:[['Date & Time','Name','Email','Phone','Concern','Message','Status']]};
  const results=[{...info,permissions:[{type:'anyone'}]}, {...info,capabilities:{canEdit:false}}, info,{},info,header,{},info,header,{updates:{updatedRows:1,updatedColumns:7}}];
  const calls=t.mock.method(globalThis,'fetch',async()=>Response.json(results.shift()));
  for (let i=0;i<4;i++) await assert.rejects(save('test',data));
  await save('test',data);
  const posts=calls.mock.calls.filter(c=>c.arguments[1].method==='POST');
  assert.equal(posts.length,2);
  const [url,options]=posts.at(-1).arguments;
  assert.match(url,/valueInputOption=RAW/);
  assert.deepEqual(JSON.parse(options.body).values[0].slice(1),[...Object.values(data),'New']);
});
