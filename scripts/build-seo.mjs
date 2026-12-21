import {mkdir,writeFile,readFile} from "node:fs/promises";
import {dirname,resolve} from "node:path";
import {fileURLToPath} from "node:url";
import {generatePages,homeFallback} from "../seo-pages.mjs";
const root=fileURLToPath(new URL("../",import.meta.url)),files=generatePages();
for(const [name,content] of Object.entries(files)){const path=resolve(root,name);await mkdir(dirname(path),{recursive:true});await writeFile(path,content);}
const home=resolve(root,"index.html"),html=await readFile(home,"utf8");
if(!html.includes("<!-- g9-fallback:start -->"))throw Error("Homepage fallback markers missing");
await writeFile(home,html.replace(/<!-- g9-fallback:start -->[\s\S]*?<!-- g9-fallback:end -->/,"<!-- g9-fallback:start -->"+homeFallback()+"<!-- g9-fallback:end -->"));
console.log("Generated "+Object.keys(files).length+" files and homepage fallback.");
