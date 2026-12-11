import fs from 'fs';
import * as topo from 'topojson-client';
import {geoCentroid} from 'd3-geo';
const t=JSON.parse(fs.readFileSync('node_modules/us-atlas/counties-10m.json'));
const fc=topo.feature(t,t.objects.counties).features;
const out={};
for(const f of fc){const c=geoCentroid(f);out[f.id]={name:f.properties.name,lon:+c[0].toFixed(4),lat:+c[1].toFixed(4)};}
const st=topo.feature(t,t.objects.states).features;
const sn={};for(const s of st)sn[s.id]=s.properties.name;
fs.writeFileSync('county_cent.json',JSON.stringify({c:out,s:sn}));
console.log(Object.keys(out).length,Object.keys(sn).length);
