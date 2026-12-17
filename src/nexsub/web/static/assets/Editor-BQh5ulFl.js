import{j as t,m as o}from"./motion-Bb_BBbdI.js";import{c as n,u as l,d as c}from"./index-Djpmxmls.js";import"./react-BYmVPZXI.js";/**
 * @license lucide-react v0.468.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */const d=n("Download",[["path",{d:"M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4",key:"ih7n3h"}],["polyline",{points:"7 10 12 15 17 10",key:"2ggqvy"}],["line",{x1:"12",x2:"12",y1:"15",y2:"3",key:"1vk2je"}]]);function p({job:a,onBack:i}){const{t:e}=l();return t.jsxs(o.div,{initial:{opacity:0,y:12},animate:{opacity:1,y:0},className:"mx-auto max-w-4xl px-4 py-12 sm:px-6",children:[t.jsx("button",{type:"button",onClick:i,className:"btn-ghost mb-6 text-xs",children:e("editor.back")}),t.jsx("h1",{className:"text-3xl font-semibold tracking-tight",children:e("editor.title")}),t.jsx("p",{className:"muted mt-2 text-sm",children:e("editor.subtitle")}),t.jsx("div",{className:"card mt-8 flex flex-wrap gap-3 p-6",children:Object.keys(a.files).map(s=>t.jsxs("a",{className:"btn-ghost",href:c(a.id,s),download:!0,children:[t.jsx(d,{className:"h-4 w-4","aria-hidden":!0}),".",s]},s))})]})}export{p as Editor};
