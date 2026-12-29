// Copy only public assets to an isolated, fresh directory. No backend, .git or secrets.
import {mkdir,cp,readdir,readFile,writeFile,stat} from "node:fs/promises";
import {resolve,join,dirname} from "node:path";
import {fileURLToPath} from "node:url";
import {execFileSync} from "node:child_process";
const root=fileURLToPath(new URL("../",import.meta.url)),out=resolve(process.argv[2]||"."),site=new URL(process.argv[3]||"https://invalid.example/");
if(!process.argv[2]||!process.argv[3]||site.protocol!=="https:"||site.username||site.password||site.pathname!=="/"||site.search||site.hash)throw Error("Usage: node scripts/stage-web.mjs /absolute/new-release-dir https://your-domain/");
if(out===resolve(root)||out.startsWith(resolve(root)+"/")||out==="/"||resolve(root).startsWith(out+"/"))throw Error("Use an isolated release directory outside the repo");
await mkdir(out,{recursive:true});if((await readdir(out)).length)throw Error("Release directory must be empty");
for(const name of await readdir(root)){if(/^[a-zA-Z0-9_-]+\.(?:mjs|css)$/.test(name)||name==="index.html")await cp(join(root,name),join(out,name));}
for(const name of ["assets","live","manifest.webmanifest","sw.js"])await cp(join(root,name),join(out,name),{recursive:true});
await cp(join(root,"admin"),join(out,"admin"),{recursive:true});
const old="https://firozalikhan34.github.io/mpghoomo/",replace=async(name,a,b)=>{const p=join(out,name),s=await readFile(p,"utf8");if(!s.includes(a))throw Error("Missing config: "+name);await writeFile(p,s.replaceAll(a,b));};
await replace("growth-core.mjs",old,site.href);
await replace("index.html",old,site.href);
await replace("live-mode.mjs","LIVE_MODE=false","LIVE_MODE=true");
await mkdir(join(out,"scripts"),{recursive:true});await cp(join(root,"scripts/build-seo.mjs"),join(out,"scripts/build-seo.mjs"));
// Production SEO pages are served from the published database by FastAPI.
const hp=join(out,"index.html");await writeFile(hp,(await readFile(hp,"utf8")).replace(/<!-- g9-fallback:start -->[\s\S]*?<!-- g9-fallback:end -->/,'<!-- g9-fallback:start --><main class="g9-guide g9-wrap" id="main"><section class="g9-panel g9-intro"><a href="/"><img src="/assets/mark.svg" width="48" height="48" alt="MPGhoomo"></a><p class="g9-label">MPGHOOMO · दिल से घूमो</p><h1>Explore Madhya Pradesh</h1><p>MPGhoomo is an independent travel discovery platform for Madhya Pradesh, operated by Orcan AI. Explore heritage towns, temples, forests, riverside destinations and lesser-known villages through our public guides. Find attractions, practical travel notes and source-linked local experiences without signing in. Check current opening hours, access and safety with local authorities before travelling.</p><div class="g9-nearby"><a href="/destinations/">Destinations</a><a href="/guides/">Travel guides</a><a href="/guides/events/">Events &amp; festivals</a><a href="/travel-tips.html">Travel reading room</a></div></section><section class="g9-panel"><h2>Plan your trip</h2><p>Browse <a href="/guides/heritage/">heritage destinations</a>, <a href="/guides/nature/">nature escapes</a>, <a href="/guides/spiritual/">spiritual places</a> and <a href="/guides/hidden-gems/">hidden gems</a>. Find weekend ideas <a href="/guides/near-indore/">near Indore</a> and <a href="/guides/near-bhopal/">near Bhopal</a>.</p><h2>About and support</h2><nav><a href="/about.html">About us</a> · <a href="/contact.html">Contact us</a> · <a href="/privacy.html">Privacy policy</a> · <a href="/terms.html">Terms and conditions</a> · <a href="/disclaimer.html">Disclaimer</a> · <a href="/cookies.html">Cookie choices</a> · <a href="/refund-policy.html">Refund policy</a> · <a href="/editorial-policy.html">Editorial &amp; copyright</a> · <a href="/faq.html">FAQ</a> · <a href="/travel-tips.html">Travel reading room</a></nav></section></main><!-- g9-fallback:end -->'));
const publisher=process.env.ADSENSE_PUBLISHER||"";if(publisher){if(!/^pub-\d{16}$/.test(publisher))throw Error("Invalid AdSense publisher ID");await writeFile(hp,(await readFile(hp,"utf8")).replace("</head>",'<meta name="google-adsense-account" content="ca-'+publisher+'"></head>'));}
const verification=process.env.GOOGLE_SITE_VERIFICATION||"";if(verification){if(!/^[A-Za-z0-9_-]{15,200}$/.test(verification))throw Error("Invalid Search Console verification token");await writeFile(hp,(await readFile(hp,"utf8")).replace("</head>",'<meta name="google-site-verification" content="'+verification+'"></head>'));}
await writeFile(join(out,"robots.txt"),"User-agent: *\nDisallow: /admin/\nDisallow: /live/\nDisallow: /api/\nAllow: /api/v1/media/\nAllow: /api/v1/catalog$\nAllow: /api/v1/public-settings$\nAllow: /api/v1/site-logo$\nSitemap: "+site.href+"sitemap.xml\n");
console.log("Public release staged: "+out);

// Preload the staged static module graph in parallel instead of discovering it sequentially.
const seen=new Set();
async function graph(rel){
 if(seen.has(rel))return;
 seen.add(rel);
 const source=await readFile(join(out,rel),"utf8");
 const specs=[...source.matchAll(/^\s*(?:import\s+(?:[^;\n]*?\s+from\s+)?|export\s+[^;\n]*?\s+from\s+)["'](\.[^"']+\.mjs)["']/gm)].map(m=>m[1]);
 for(const spec of specs){
  const path=resolve(out,dirname(rel),spec);
  if(!path.startsWith(out+"/"))throw Error("Module outside release");
  await graph(path.slice(out.length+1));
 }
}
await graph("app.mjs");
const hints=[...seen].filter(rel=>rel!=="app.mjs").map(rel=>'<link rel="modulepreload" href="./'+rel+'">').join("\n");
await writeFile(hp,(await readFile(hp,"utf8")).replace("</head>",'<link rel="preconnect" href="https://upload.wikimedia.org"><link rel="dns-prefetch" href="https://i.ytimg.com">\n'+hints+"\n</head>"));
