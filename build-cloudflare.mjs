import {mkdir,copyFile,readFile,writeFile,readdir} from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
process.chdir(fileURLToPath(new URL('.',import.meta.url)));
const pages = process.argv.includes('--pages');
const out = pages ? 'dist/pages' : 'dist/worker';
await mkdir(out+'/assets',{recursive:true});
const html = await readFile('index.html','utf8');
const files = [...new Set([...html.matchAll(/assets\/[\w-]+\.(?:png|svg|jpg|webp)/g)].map(m=>m[0]))];
for (const name of files) await copyFile(name,out+'/'+name);
const script = `
  const apiUrl = location.hostname.endsWith('.github.io')
    ? 'https://dr-raksha-physio.pages.dev/api/enquiry'
    : '/api/enquiry';
  form.action = apiUrl;
  const enquiryFields = form.querySelector('fieldset');
  const availability = async () => {
    try {
      const response = await fetch(apiUrl,{cache:'no-store'});
      if (response.ok && (await response.json()).ready === true) {
        enquiryFields.disabled = false;
        feedback.textContent = '';
        return;
      }
    } catch {}
    feedback.textContent = 'Online enquiries are currently unavailable. Please try again later.';
  };
  feedback.textContent = 'Checking availability…';
  availability();
`;
const marker = "  form.addEventListener('submit',";
if (!html.includes(marker)) throw Error('Form missing');
await writeFile(out+'/index.html',html.replace(marker,script+marker));
if (pages) await copyFile('cloudflare.mjs',out+'/_worker.js');
const allowed = new Set(['index.html','assets',...files,...(pages?['_worker.js']:[])]);
for (const f of await readdir(out,{recursive:true})) if (!allowed.has(f)) throw Error('Unexpected file '+f);
console.log(out,files.length,'assets');
