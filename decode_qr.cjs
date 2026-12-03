'use strict';
// Local pipe only. No URLs, downloads, browser sessions or network libraries.
const readline=require('node:readline');
const jsQR=require('./vendor/jsQR.js');
readline.createInterface({input:process.stdin,crlfDelay:Infinity}).on('line',line=>{
 try{
  const p=JSON.parse(line);
  if(!Number.isInteger(p.width)||!Number.isInteger(p.height)||p.width<1||p.height<1||p.width*p.height>4000000)throw Error('dimensions');
  const b=Buffer.from(p.rgba,'base64');if(b.length!==p.width*p.height*4)throw Error('pixels');
  const q=jsQR(new Uint8ClampedArray(b.buffer,b.byteOffset,b.length),p.width,p.height,{inversionAttempts:'attemptBoth'});
  process.stdout.write(JSON.stringify({ok:true,data:q?.data??null})+'\n');
 }catch{process.stdout.write('{"ok":false}\n');}
});
