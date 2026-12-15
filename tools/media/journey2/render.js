// node render.js edl.json outdir scale  -> outdir/%05d.jpg  (drives compose.html frame by frame)
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const [edlP,out,sc]=process.argv.slice(2);const E=JSON.parse(fs.readFileSync(edlP));fs.mkdirSync(out,{recursive:true});
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:E.W,height:E.H},deviceScaleFactor:+sc});
 await p.addInitScript(`window.EDL=${JSON.stringify(E)}`);await p.goto('file://'+path.resolve(__dirname,'compose.html'));await p.waitForFunction('window.ready');await p.evaluate(()=>document.fonts.ready);
 const N=Math.round(E.duration*E.fps);for(let f=0;f<N;f++){await p.evaluate(t=>render(t),f/E.fps);await p.screenshot({path:`${out}/${String(f).padStart(5,'0')}.jpg`,type:'jpeg',quality:92});if(f%100==0)console.log(f,'/',N)}
 await b.close()})();
