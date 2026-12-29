// Small RFC4180-style CSV reader; UTF-8, quoted cells and multiline descriptions.
export function parseDestinations(text){
 if(typeof text!=="string"||text.length>500000)throw Error("CSV is too large (max 500 KB)");
 const rows=[];let row=[],field="",quoted=false,closed=false;
 for(let i=0;i<text.length;i++){const c=text[i];if(quoted){if(c==='"'){if(text[i+1]==='"'){field+='"';i++;}else{quoted=false;closed=true;}}else field+=c;continue;}
 if(c==='"'&&!field&&!closed){quoted=true;continue;}if(c===","||c==="\n"||c==="\r"){row.push(field);field="";closed=false;if(c!==","){if(c==="\r"&&text[i+1]==="\n")i++;if(row.some(x=>x.trim()))rows.push(row);row=[];}continue;}if(closed)throw Error("Unexpected text after a quoted field");if(c==='"')throw Error("Unexpected quote");field+=c;}
 if(quoted)throw Error("Unclosed CSV quote");row.push(field);if(row.some(x=>x.trim()))rows.push(row);
 if(rows.length<2||rows.length>101)throw Error("Use 1–100 destination rows");
 const keys=rows.shift().map(x=>x.trim().replace(/^\uFEFF/,""));
 const required=["title","hindi","district","category","description"],allowed=[...required,"latitude","longitude","headline","tags","featured","hidden","source","image","credit","license"];
 if(new Set(keys).size!==keys.length||required.some(x=>!keys.includes(x))||keys.some(x=>!allowed.includes(x)))throw Error("CSV headers must match the template");
 return rows.map((cells,i)=>{if(cells.length!==keys.length)throw Error("Row "+(i+2)+": wrong column count");const d=Object.fromEntries(keys.map((k,j)=>[k,cells[j].trim()]));for(const k of required)if(!d[k])throw Error("Row "+(i+2)+": missing "+k);
 if(!!d.latitude!==!!d.longitude)throw Error("Row "+(i+2)+": enter both coordinates or leave both empty");
 for(const k of ["latitude","longitude"]){if(!d[k]){d[k]=null;continue;}const n=Number(d[k]);if(!Number.isFinite(n)||Math.abs(n)>(k==="latitude"?90:180))throw Error("Row "+(i+2)+": invalid coordinates");d[k]=n;}
 for(const k of ["featured","hidden"]){if(k in d){if(!["true","false","1","0",""].includes(d[k].toLowerCase()))throw Error("Row "+(i+2)+": invalid boolean");d[k]=["true","1"].includes(d[k].toLowerCase());}}return d;});
}
export const template="title,hindi,district,category,latitude,longitude,description,headline,tags,featured,hidden,source,image,credit,license\n";
