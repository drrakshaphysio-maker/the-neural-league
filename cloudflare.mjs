const book = '1JNc7BZJJGPmZkOqc5OFfDuZR7j0CJm-Lv0ztrdlQkvI';
const values = 'https://sheets.googleapis.com/v4/spreadsheets/' + book + '/values/Web!';
const headers = ['Date & Time','Name','Email','Phone','Concern','Message','Status'];
const tokenURL = 'https://oauth2.googleapis.com/token';
const utf8 = new TextEncoder();
const base64url = bytes => btoa(String.fromCharCode(...bytes)).replaceAll('+','-').replaceAll('/','_').replace(/=+$/, '');
const encode = value => base64url(utf8.encode(JSON.stringify(value)));
let cached;

async function googleToken(secret) {
  const now = Math.floor(Date.now()/1000);
  if (!secret) throw Error('unconfigured');
  if (cached && cached.expires > now) return cached.token;
  const {private_key,client_email} = JSON.parse(secret);
  const der = Uint8Array.from(atob(private_key.replace(/-----[^-]+-----|\s/g,'')), c=>c.charCodeAt(0));
  const key = await crypto.subtle.importKey('pkcs8',der,{name:'RSASSA-PKCS1-v1_5',hash:'SHA-256'},false,['sign']);
  const message = encode({alg:'RS256',typ:'JWT'})+'.'+encode({
    iss:client_email, scope:'https://www.googleapis.com/auth/spreadsheets https://www.googleapis.com/auth/drive.metadata.readonly',
    aud:tokenURL, iat:now, exp:now+3600
  });
  const signature = await crypto.subtle.sign('RSASSA-PKCS1-v1_5',key,utf8.encode(message));
  const response = await fetch(tokenURL,{method:'POST',redirect:'error',signal:AbortSignal.timeout(10000),
    body:new URLSearchParams({grant_type:'urn:ietf:params:oauth:grant-type:jwt-bearer',assertion:message+'.'+base64url(new Uint8Array(signature))})});
  if (!response.ok) throw Error('auth');
  const data = await response.json();
  if (!data.access_token) throw Error('auth');
  cached = {token:data.access_token,expires:now+data.expires_in-120};
  return cached.token;
}

async function google(url,token,body) {
  const response = await fetch(url,{method:body?'POST':'GET',redirect:'error',signal:AbortSignal.timeout(12000),
    headers:{Authorization:'Bearer '+token,'Content-Type':'application/json'},body:body?JSON.stringify(body):undefined});
  if (!response.ok) throw Error('google');
  return response.json();
}

export async function save(token,fields) {
  const info = await google('https://www.googleapis.com/drive/v3/files/'+book+'?fields=capabilities(canEdit),permissions(type,role)',token);
  if (!info.capabilities?.canEdit || !info.permissions?.length ||
      info.permissions.some(p=>!['user','group'].includes(p.type))) throw Error('sharing');
  const table = await google(values+'A1:G1',token);
  if (JSON.stringify(table.values?.[0])!==JSON.stringify(headers)) throw Error('headers');
  if (!fields) return;
  const time = new Date(Date.now()+330*60000).toISOString().slice(0,19).replace('T',' ');
  const row = [time,fields.name,fields.email,fields.phone,fields.concern||'General enquiry',fields.message,'New'];
  const result = await google(values+'A1:G:append?valueInputOption=RAW&insertDataOption=INSERT_ROWS',token,{values:[row]});
  if (result.updates?.updatedRows!==1 || result.updates.updatedColumns!==7) throw Error('unconfirmed');
}

export function validate(data) {
  if (!data || typeof data!=='object' || Array.isArray(data)) return;
  const fields = {};
  for(const [k,max] of Object.entries({name:100,email:150,phone:25,concern:100,message:1200})) {
    const value=data[k]??'';
    if(typeof value!=='string'||value.length>max||value.includes('\0')||(k!=='message' && /[\r\n]/.test(value))) return;
    fields[k]=value.trim();
  }
  if(fields.name && /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(fields.email)) return fields;
}

const allowedOrigins = new Set([
  'https://drrakshaphysio-maker.github.io',
  'https://dr-raksha-physio.pages.dev'
]);
const reply = (data,status=200,origin) => Response.json(data,{status,headers:{
  'Cache-Control':'no-store',
  ...(origin && allowedOrigins.has(origin)?{'Access-Control-Allow-Origin':origin,'Vary':'Origin'}:{})
}});
export default {
  async fetch(request,env) {
    const url = new URL(request.url);
    if (url.pathname!=='/api/enquiry') return env.ASSETS.fetch(request);
    const origin=request.headers.get('Origin');
    if (request.method==='OPTIONS') {
      if (!origin || (origin!==url.origin && !allowedOrigins.has(origin))) return reply({sent:false},403,origin);
      return new Response(null,{status:204,headers:{
        'Access-Control-Allow-Origin':origin,
        'Access-Control-Allow-Methods':'GET, POST, OPTIONS',
        'Access-Control-Allow-Headers':'Content-Type',
        'Vary':'Origin'
      }});
    }
    const check = request.method==='GET';
    if (!check && request.method!=='POST') return reply({sent:false},405,origin);
    let fields;
    if (!check) {
      if (!origin || (origin!==url.origin && !allowedOrigins.has(origin))) return reply({sent:false},403,origin);
      if (request.headers.get('Content-Type')?.split(';')[0]!=='application/json') return reply({sent:false},415);
      const length = Number(request.headers.get('Content-Length'));
      if (!length || length>16384) return reply({sent:false},413);
      try { fields=validate(await request.json()); } catch {}
      if (!fields) return reply({sent:false},400);
    }
    try {
      await save(await googleToken(env.SHEETS_CREDENTIALS),fields);
      return reply(check?{ready:true}:{sent:true},200,origin);
    } catch {
      return reply(check?{ready:false}:{sent:false},503,origin);
    }
  }
};
