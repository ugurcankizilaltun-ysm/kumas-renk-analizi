import { useState, useCallback, useMemo } from "react";

// ============== Color Science ==============
function sRGBtoLinear(c) {
  c = c / 255;
  return c <= 0.04045 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4);
}
function linearToXYZ(r, g, b) {
  return {
    x: 0.4124564 * r + 0.3575761 * g + 0.1804375 * b,
    y: 0.2126729 * r + 0.7151522 * g + 0.0721750 * b,
    z: 0.0193339 * r + 0.1191920 * g + 0.9503041 * b,
  };
}
function xyzToLab(x, y, z, Xn, Yn, Zn) {
  const f = (t) => (t > 0.008856 ? Math.cbrt(t) : 7.787 * t + 16 / 116);
  return { L: 116 * f(y / Yn) - 16, a: 500 * (f(x / Xn) - f(y / Yn)), b: 200 * (f(y / Yn) - f(z / Zn)) };
}
const ILLUMINANTS = {
  D65: { Xn: 0.95047, Yn: 1.0, Zn: 1.08883, label: "D65 (Gün Işığı)" },
  CWF: { Xn: 0.99186, Yn: 1.0, Zn: 0.67393, label: "CWF (F02)" },
  F11: { Xn: 1.00962, Yn: 1.0, Zn: 0.64350, label: "F11 (TL84)" },
  A:   { Xn: 1.09850, Yn: 1.0, Zn: 0.35585, label: "A (Tungsten)" },
};
function rgbToLab(r, g, b, illuminant = "D65") {
  const lr = sRGBtoLinear(r), lg = sRGBtoLinear(g), lb = sRGBtoLinear(b);
  const { x, y, z } = linearToXYZ(lr, lg, lb);
  const wp = ILLUMINANTS[illuminant];
  return xyzToLab(x, y, z, wp.Xn, wp.Yn, wp.Zn);
}
function labToLCH(lab) {
  const C = Math.sqrt(lab.a * lab.a + lab.b * lab.b);
  let H = Math.atan2(lab.b, lab.a) * (180 / Math.PI);
  if (H < 0) H += 360;
  return { L: lab.L, C, H };
}

// ============== CMC(l:c) ==============
function deltaCMC(lab1, lab2, l = 2, c = 1) {
  const L1 = lab1.L, a1 = lab1.a, b1 = lab1.b;
  const L2 = lab2.L, a2 = lab2.a, b2 = lab2.b;
  const C1 = Math.sqrt(a1*a1+b1*b1), C2 = Math.sqrt(a2*a2+b2*b2);
  const dL = L2-L1, dC = C2-C1;
  const da = a2-a1, db = b2-b1;
  const dH2 = da*da+db*db-dC*dC;
  const dH = dH2 > 0 ? Math.sqrt(dH2) : 0;
  let H1 = Math.atan2(b1, a1) * (180 / Math.PI);
  if (H1 < 0) H1 += 360;
  const T = (H1 >= 164 && H1 <= 345)
    ? 0.56 + Math.abs(0.2 * Math.cos((H1 + 168) * Math.PI / 180))
    : 0.36 + Math.abs(0.4 * Math.cos((H1 + 35) * Math.PI / 180));
  const SL = L1 < 16 ? 0.511 : (0.040975 * L1) / (1 + 0.01765 * L1);
  const SC = (0.0638 * C1) / (1 + 0.0131 * C1) + 0.638;
  const F = Math.sqrt(Math.pow(C1, 4) / (Math.pow(C1, 4) + 1900));
  const SH = SC * (F * T + 1 - F);
  const dLs = dL / (l * SL), dCs = dC / (c * SC), dHs = dH / SH;
  return { DE: Math.sqrt(dLs*dLs+dCs*dCs+dHs*dHs), DL: dLs, DC: dCs, DH: dHs };
}

// ============== CIEDE2000 with components ==============
function deltaCIEDE2000(lab1, lab2) {
  const { L: L1, a: a1, b: b1 } = lab1;
  const { L: L2, a: a2, b: b2 } = lab2;
  const rad = Math.PI / 180, deg = 180 / Math.PI;
  const C1 = Math.sqrt(a1*a1+b1*b1), C2 = Math.sqrt(a2*a2+b2*b2);
  const mC = (C1+C2)/2, mC7 = Math.pow(mC,7);
  const G = 0.5*(1-Math.sqrt(mC7/(mC7+Math.pow(25,7))));
  const a1p=a1*(1+G), a2p=a2*(1+G);
  const C1p=Math.sqrt(a1p*a1p+b1*b1), C2p=Math.sqrt(a2p*a2p+b2*b2);
  let h1p=Math.atan2(b1,a1p)*deg; if(h1p<0)h1p+=360;
  let h2p=Math.atan2(b2,a2p)*deg; if(h2p<0)h2p+=360;
  const dLp=L2-L1, dCp=C2p-C1p;
  let dhp;
  if(C1p*C2p===0)dhp=0;
  else if(Math.abs(h2p-h1p)<=180)dhp=h2p-h1p;
  else if(h2p-h1p>180)dhp=h2p-h1p-360;
  else dhp=h2p-h1p+360;
  const dHp=2*Math.sqrt(C1p*C2p)*Math.sin((dhp/2)*rad);
  const mLp=(L1+L2)/2, mCp=(C1p+C2p)/2;
  let mhp;
  if(C1p*C2p===0)mhp=h1p+h2p;
  else if(Math.abs(h1p-h2p)<=180)mhp=(h1p+h2p)/2;
  else if(h1p+h2p<360)mhp=(h1p+h2p+360)/2;
  else mhp=(h1p+h2p-360)/2;
  const T=1-0.17*Math.cos((mhp-30)*rad)+0.24*Math.cos(2*mhp*rad)+0.32*Math.cos((3*mhp+6)*rad)-0.20*Math.cos((4*mhp-63)*rad);
  const SL=1+0.015*Math.pow(mLp-50,2)/Math.sqrt(20+Math.pow(mLp-50,2));
  const SC=1+0.045*mCp;
  const SH=1+0.015*mCp*T;
  const mCp7=Math.pow(mCp,7);
  const RT=-2*Math.sqrt(mCp7/(mCp7+Math.pow(25,7)))*Math.sin(60*rad*Math.exp(-Math.pow((mhp-275)/25,2)));
  const dLs=dLp/SL, dCs=dCp/SC, dHs=dHp/SH;
  const DE=Math.sqrt(dLs*dLs+dCs*dCs+dHs*dHs+RT*dCs*dHs);
  return { DE, DL: dLs, DC: dCs, DH: dHs };
}

// ============== Helpers ==============
function getAvgColor(ctx, x, y, w, h) {
  const data = ctx.getImageData(x, y, w, h).data;
  let rT=0,gT=0,bT=0,count=0;
  for(let i=0;i<data.length;i+=4){rT+=data[i];gT+=data[i+1];bT+=data[i+2];count++;}
  return {r:Math.round(rT/count),g:Math.round(gT/count),b:Math.round(bT/count)};
}
function getGridLab(ctx, w, h, illuminant, gridSize=8) {
  const cw=Math.floor(w/gridSize), ch=Math.floor(h/gridSize);
  const labs=[];
  for(let gy=0;gy<gridSize;gy++)
    for(let gx=0;gx<gridSize;gx++){
      const avg=getAvgColor(ctx,gx*cw,gy*ch,cw,ch);
      labs.push(rgbToLab(avg.r,avg.g,avg.b,illuminant));
    }
  const aL=labs.reduce((s,v)=>s+v.L,0)/labs.length;
  const aa=labs.reduce((s,v)=>s+v.a,0)/labs.length;
  const ab=labs.reduce((s,v)=>s+v.b,0)/labs.length;
  return {L:aL,a:aa,b:ab};
}

// ============== Customer Presets ==============
const CUSTOMERS = {
  nike_labdip: { name:"Nike — Lab Dip", illuminants:["D65","CWF","A"], tol:{DE:0.70,DL:0.40,DC:0.40,DH:0.40}, secondaryDE:{CWF:1.0,A:1.0} },
  nike_prod:   { name:"Nike — Prodüksiyon", illuminants:["D65","CWF","A"], tol:{DE:1.20,DL:0.97,DC:0.50,DH:0.50}, secondaryDE:{CWF:1.5,A:1.5} },
  lacoste:     { name:"Lacoste", illuminants:["D65","F11"], tol:{DE:1.0,DL:1.0,DC:1.0,DH:0.5}, secondaryDE:{F11:1.0} },
  custom:      { name:"Özel Tolerans", illuminants:["D65"], tol:{DE:2.0,DL:1.0,DC:1.0,DH:1.0}, secondaryDE:{} },
};

const ZONES = ["Sol Kanat","Orta","Sağ Kanat"];
const ZONE_KEYS = ["left","center","right"];
const levelColors = { pass:"#10b981", warn:"#eab308", fail:"#ef4444" };

export default function FabricAnalyzer() {
  const [customer, setCustomer] = useState(null);
  const [images, setImages] = useState({ left:null, center:null, right:null });
  const [rawZones, setRawZones] = useState(null); // stores labByIll per zone
  const [analyzing, setAnalyzing] = useState(false);
  const [formula, setFormula] = useState("cmc"); // "cmc" or "de2000"

  const preset = customer ? CUSTOMERS[customer] : null;

  const handleUpload = useCallback((zone, file) => {
    if (!file) return;
    const reader = new FileReader();
    reader.onload = (e) => { setImages(p => ({...p,[zone]:e.target.result})); setRawZones(null); };
    reader.readAsDataURL(file);
  }, []);

  const analyze = useCallback(() => {
    if (!preset) return;
    setAnalyzing(true);
    const canvas = document.createElement("canvas");
    const ctx = canvas.getContext("2d",{willReadFrequently:true});
    const zoneData = {};
    let loaded = 0;
    ZONE_KEYS.forEach((key, idx) => {
      const img = new Image();
      img.onload = () => {
        canvas.width=img.width; canvas.height=img.height;
        ctx.drawImage(img,0,0);
        const avg = getAvgColor(ctx,0,0,img.width,img.height);
        const labByIll = {};
        preset.illuminants.forEach(ill => { labByIll[ill] = getGridLab(ctx,img.width,img.height,ill); });
        zoneData[key] = { name:ZONES[idx], rgb:avg, labByIll };
        loaded++;
        if (loaded === 3) { setRawZones(zoneData); setAnalyzing(false); }
      };
      img.src = images[key];
    });
  }, [images, preset]);

  // Compute comparisons dynamically based on formula toggle
  const results = useMemo(() => {
    if (!rawZones || !preset) return null;
    const pairs = [
      {from:"left",to:"center",label:"Sol ↔ Orta"},
      {from:"center",to:"right",label:"Orta ↔ Sağ"},
      {from:"left",to:"right",label:"Sol ↔ Sağ"},
    ];
    const comparisons = pairs.map(p => {
      const illResults = {};
      preset.illuminants.forEach(ill => {
        const lab1 = rawZones[p.from].labByIll[ill];
        const lab2 = rawZones[p.to].labByIll[ill];
        illResults[ill] = formula === "cmc" ? deltaCMC(lab1,lab2,2,1) : deltaCIEDE2000(lab1,lab2);
      });
      return {...p, illResults};
    });
    return { zones: rawZones, comparisons };
  }, [rawZones, preset, formula]);

  const allUploaded = images.left && images.center && images.right;
  const formulaLabel = formula === "cmc" ? "CMC 2:1" : "CIEDE2000";

  const s = { bg:"#0a0e17", card:"rgba(255,255,255,0.04)", border:"rgba(255,255,255,0.08)", accent:"#a78bfa", text:"#e2e8f0", muted:"#94a3b8", dim:"#64748b" };

  // Customer selection
  if (!customer) {
    return (
      <div style={{minHeight:"100vh",background:`linear-gradient(160deg,${s.bg},#121928,#0d1520)`,color:s.text,fontFamily:"'JetBrains Mono',monospace",padding:24,display:"flex",alignItems:"center",justifyContent:"center"}}>
        <link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@300;400;500;600;700&family=Space+Grotesk:wght@400;500;600;700&display=swap" rel="stylesheet"/>
        <div style={{maxWidth:520,width:"100%"}}>
          <div style={{textAlign:"center",marginBottom:40}}>
            <h1 style={{fontFamily:"'Space Grotesk',sans-serif",fontSize:28,fontWeight:700,background:"linear-gradient(90deg,#60a5fa,#a78bfa,#f472b6)",WebkitBackgroundClip:"text",WebkitTextFillColor:"transparent",margin:0}}>Kumaş Renk Analizi</h1>
            <p style={{color:s.muted,fontSize:13,marginTop:8}}>Müşteri standardını seçerek başlayın</p>
          </div>
          {Object.entries(CUSTOMERS).map(([k,v]) => (
            <button key={k} onClick={()=>setCustomer(k)} style={{width:"100%",padding:"16px 20px",marginBottom:12,background:s.card,border:`1px solid ${s.border}`,borderRadius:12,color:s.text,fontSize:14,fontFamily:"'Space Grotesk',sans-serif",cursor:"pointer",textAlign:"left",display:"flex",justifyContent:"space-between",alignItems:"center",transition:"all 0.2s"}}
              onMouseOver={e=>e.currentTarget.style.borderColor=s.accent} onMouseOut={e=>e.currentTarget.style.borderColor=s.border}>
              <div>
                <div style={{fontWeight:600,marginBottom:4}}>{v.name}</div>
                <div style={{fontSize:11,color:s.dim}}>ΔE ≤ {v.tol.DE} • Işık: {v.illuminants.join(", ")}</div>
              </div>
              <span style={{fontSize:20,color:s.dim}}>→</span>
            </button>
          ))}
        </div>
      </div>
    );
  }

  const tolCheck = (val, limit) => Math.abs(val)<=limit?"pass":Math.abs(val)<=limit*1.25?"warn":"fail";
  const deCheck = (val, limit) => val<=limit?"pass":val<=limit*1.25?"warn":"fail";

  return (
    <div style={{minHeight:"100vh",background:`linear-gradient(160deg,${s.bg},#121928,#0d1520)`,color:s.text,fontFamily:"'JetBrains Mono',monospace",padding:24}}>
      <link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@300;400;500;600;700&family=Space+Grotesk:wght@400;500;600;700&display=swap" rel="stylesheet"/>
      <div style={{maxWidth:1000,margin:"0 auto"}}>
        {/* Header */}
        <div style={{display:"flex",justifyContent:"space-between",alignItems:"center",marginBottom:24}}>
          <div>
            <h1 style={{fontFamily:"'Space Grotesk',sans-serif",fontSize:24,fontWeight:700,background:"linear-gradient(90deg,#60a5fa,#a78bfa,#f472b6)",WebkitBackgroundClip:"text",WebkitTextFillColor:"transparent",margin:0}}>Kumaş Renk Analizi</h1>
            <p style={{color:s.muted,fontSize:12,marginTop:4}}>{preset.name}</p>
          </div>
          <button onClick={()=>{setCustomer(null);setRawZones(null);setImages({left:null,center:null,right:null});setFormula("cmc");}}
            style={{background:s.card,border:`1px solid ${s.border}`,borderRadius:8,color:s.muted,padding:"8px 14px",fontSize:11,cursor:"pointer",fontFamily:"inherit"}}>
            ← Müşteri Değiştir
          </button>
        </div>

        {/* Tolerance bar */}
        <div style={{background:s.card,border:`1px solid ${s.border}`,borderRadius:12,padding:"12px 18px",marginBottom:20,display:"flex",gap:24,flexWrap:"wrap",fontSize:11,color:s.muted}}>
          <span><b style={{color:s.text}}>ΔE</b> ≤ {preset.tol.DE}</span>
          <span><b style={{color:s.text}}>ΔL</b> ±{preset.tol.DL}</span>
          <span><b style={{color:s.text}}>ΔC</b> ±{preset.tol.DC}</span>
          <span><b style={{color:s.text}}>ΔH</b> ±{preset.tol.DH}</span>
          <span><b style={{color:s.text}}>Işık:</b> {preset.illuminants.map(i=>ILLUMINANTS[i].label).join(" / ")}</span>
        </div>

        {/* Upload */}
        <div style={{display:"grid",gridTemplateColumns:"repeat(3,1fr)",gap:14,marginBottom:20}}>
          {ZONE_KEYS.map((key,idx)=>(
            <div key={key} style={{background:s.card,border:`1px solid ${images[key]?"rgba(167,139,250,0.3)":s.border}`,borderRadius:12,overflow:"hidden"}}>
              <div style={{padding:"8px 12px",background:"rgba(255,255,255,0.03)",borderBottom:"1px solid rgba(255,255,255,0.06)",fontSize:11,fontWeight:600,color:s.muted,display:"flex",alignItems:"center",gap:6}}>
                <span style={{width:7,height:7,borderRadius:"50%",background:images[key]?s.accent:"#334155"}}/>
                {ZONES[idx]}
              </div>
              <label style={{display:"flex",alignItems:"center",justifyContent:"center",height:140,cursor:"pointer",overflow:"hidden"}}>
                <input type="file" accept="image/*" style={{display:"none"}} onChange={e=>handleUpload(key,e.target.files[0])}/>
                {images[key]?<img src={images[key]} style={{width:"100%",height:"100%",objectFit:"cover"}}/>:(
                  <div style={{textAlign:"center",color:"#475569"}}><div style={{fontSize:24,marginBottom:4}}>📷</div><div style={{fontSize:10}}>Fotoğraf Yükle</div></div>
                )}
              </label>
            </div>
          ))}
        </div>

        {allUploaded && (
          <button onClick={analyze} disabled={analyzing} style={{
            width:"100%",padding:"13px",background:analyzing?"#334155":"linear-gradient(135deg,#7c3aed,#a78bfa)",
            border:"none",borderRadius:10,color:"#fff",fontSize:14,fontWeight:600,
            fontFamily:"'Space Grotesk',sans-serif",cursor:analyzing?"wait":"pointer",marginBottom:24}}>
            {analyzing?"Analiz ediliyor...":"Analizi Başlat"}
          </button>
        )}

        {/* Results */}
        {results && (
          <div>
            {/* Zone colors */}
            <h2 style={{fontFamily:"'Space Grotesk',sans-serif",fontSize:15,fontWeight:600,color:"#cbd5e1",marginBottom:12}}>Bölge Renk Parametreleri</h2>
            <div style={{display:"grid",gridTemplateColumns:"repeat(3,1fr)",gap:10,marginBottom:24}}>
              {ZONE_KEYS.map(key=>{
                const z=results.zones[key];
                const pLab=z.labByIll[preset.illuminants[0]];
                const lch=labToLCH(pLab);
                return(
                  <div key={key} style={{background:s.card,border:`1px solid ${s.border}`,borderRadius:10,padding:12}}>
                    <div style={{display:"flex",alignItems:"center",gap:8,marginBottom:10}}>
                      <div style={{width:32,height:32,borderRadius:6,background:`rgb(${z.rgb.r},${z.rgb.g},${z.rgb.b})`,border:"2px solid rgba(255,255,255,0.15)",flexShrink:0}}/>
                      <span style={{fontSize:11,fontWeight:600,color:s.muted}}>{z.name}</span>
                    </div>
                    <div style={{fontSize:10,lineHeight:1.8,color:s.muted}}>
                      <div><span style={{color:s.dim}}>L*:</span> <span style={{color:s.text}}>{pLab.L.toFixed(2)}</span></div>
                      <div><span style={{color:s.dim}}>a*:</span> <span style={{color:s.text}}>{pLab.a.toFixed(2)}</span></div>
                      <div><span style={{color:s.dim}}>b*:</span> <span style={{color:s.text}}>{pLab.b.toFixed(2)}</span></div>
                      <div><span style={{color:s.dim}}>C*:</span> <span style={{color:s.text}}>{lch.C.toFixed(2)}</span> <span style={{color:s.dim}}>h°:</span> <span style={{color:s.text}}>{lch.H.toFixed(1)}</span></div>
                    </div>
                  </div>
                );
              })}
            </div>

            {/* Comparison heading with formula toggle */}
            <div style={{display:"flex",justifyContent:"space-between",alignItems:"center",marginBottom:12}}>
              <h2 style={{fontFamily:"'Space Grotesk',sans-serif",fontSize:15,fontWeight:600,color:"#cbd5e1",margin:0}}>
                Kanat Farkı Karşılaştırması
              </h2>

              {/* Toggle Switch */}
              <div style={{display:"flex",alignItems:"center",gap:8}}>
                <span style={{fontSize:11,color:formula==="cmc"?s.text:s.dim,fontWeight:formula==="cmc"?600:400,transition:"all 0.2s"}}>CMC 2:1</span>
                <div
                  onClick={()=>setFormula(f=>f==="cmc"?"de2000":"cmc")}
                  style={{
                    width:48,height:26,borderRadius:13,cursor:"pointer",
                    background:formula==="cmc"?"rgba(167,139,250,0.3)":"rgba(96,165,250,0.3)",
                    border:`1px solid ${formula==="cmc"?"rgba(167,139,250,0.5)":"rgba(96,165,250,0.5)"}`,
                    position:"relative",transition:"all 0.3s",flexShrink:0,
                  }}>
                  <div style={{
                    width:20,height:20,borderRadius:"50%",
                    background:formula==="cmc"?s.accent:"#60a5fa",
                    position:"absolute",top:2,
                    left:formula==="cmc"?2:24,
                    transition:"all 0.3s",
                    boxShadow:"0 1px 4px rgba(0,0,0,0.3)",
                  }}/>
                </div>
                <span style={{fontSize:11,color:formula==="de2000"?s.text:s.dim,fontWeight:formula==="de2000"?600:400,transition:"all 0.2s"}}>CIEDE2000</span>
              </div>
            </div>

            {/* Active formula indicator */}
            <div style={{fontSize:10,color:s.dim,marginBottom:14,padding:"6px 10px",background:"rgba(255,255,255,0.02)",borderRadius:6,display:"inline-block"}}>
              Aktif: <b style={{color:formula==="cmc"?s.accent:"#60a5fa"}}>{formulaLabel}</b>
              {formula==="de2000" && <span style={{marginLeft:8,color:"#eab308"}}>⚠ Toleranslar müşteri standardı (CMC) için tanımlıdır</span>}
            </div>

            {/* Comparison cards */}
            {results.comparisons.map((comp,ci)=>(
              <div key={ci} style={{background:s.card,border:`1px solid ${s.border}`,borderRadius:10,padding:16,marginBottom:12}}>
                <div style={{fontSize:13,fontWeight:600,color:"#cbd5e1",marginBottom:12}}>{comp.label}</div>
                {preset.illuminants.map(ill=>{
                  const r=comp.illResults[ill];
                  const isPrimary=ill===preset.illuminants[0];
                  const deTol=isPrimary?preset.tol.DE:(preset.secondaryDE[ill]||preset.tol.DE);
                  const deStatus=deCheck(r.DE,deTol);
                  const dlStatus=isPrimary?tolCheck(r.DL,preset.tol.DL):null;
                  const dcStatus=isPrimary?tolCheck(r.DC,preset.tol.DC):null;
                  const dhStatus=isPrimary?tolCheck(r.DH,preset.tol.DH):null;
                  const allPass=deStatus==="pass"&&(!isPrimary||(dlStatus==="pass"&&dcStatus==="pass"&&dhStatus==="pass"));
                  return(
                    <div key={ill} style={{marginBottom:ill!==preset.illuminants[preset.illuminants.length-1]?10:0,paddingBottom:10,borderBottom:ill!==preset.illuminants[preset.illuminants.length-1]?"1px solid rgba(255,255,255,0.05)":"none"}}>
                      <div style={{display:"flex",justifyContent:"space-between",alignItems:"center",marginBottom:6}}>
                        <span style={{fontSize:11,color:s.dim,fontWeight:500}}>{ILLUMINANTS[ill].label}</span>
                        <span style={{fontSize:10,fontWeight:600,padding:"2px 8px",borderRadius:12,background:allPass?"rgba(34,197,94,0.15)":"rgba(239,68,68,0.15)",color:allPass?"#4ade80":"#f87171"}}>
                          {allPass?"UYUMLU":"UYUMSUZ"}
                        </span>
                      </div>
                      <div style={{display:"grid",gridTemplateColumns:isPrimary?"repeat(4,1fr)":"1fr",gap:6}}>
                        <div style={{background:"rgba(0,0,0,0.2)",borderRadius:6,padding:"6px 8px",borderLeft:`3px solid ${levelColors[deStatus]}`}}>
                          <div style={{fontSize:9,color:s.dim}}>ΔE {formulaLabel}</div>
                          <div style={{fontSize:14,fontWeight:700,color:levelColors[deStatus]}}>{r.DE.toFixed(3)}</div>
                          <div style={{fontSize:9,color:s.dim}}>tol ≤ {deTol}</div>
                        </div>
                        {isPrimary&&(<>
                          <div style={{background:"rgba(0,0,0,0.2)",borderRadius:6,padding:"6px 8px",borderLeft:`3px solid ${levelColors[dlStatus]}`}}>
                            <div style={{fontSize:9,color:s.dim}}>ΔL (Açıklık)</div>
                            <div style={{fontSize:14,fontWeight:700,color:levelColors[dlStatus]}}>{r.DL>=0?"+":""}{r.DL.toFixed(3)}</div>
                            <div style={{fontSize:9,color:s.dim}}>tol ±{preset.tol.DL}</div>
                          </div>
                          <div style={{background:"rgba(0,0,0,0.2)",borderRadius:6,padding:"6px 8px",borderLeft:`3px solid ${levelColors[dcStatus]}`}}>
                            <div style={{fontSize:9,color:s.dim}}>ΔC (Kroma)</div>
                            <div style={{fontSize:14,fontWeight:700,color:levelColors[dcStatus]}}>{r.DC>=0?"+":""}{r.DC.toFixed(3)}</div>
                            <div style={{fontSize:9,color:s.dim}}>tol ±{preset.tol.DC}</div>
                          </div>
                          <div style={{background:"rgba(0,0,0,0.2)",borderRadius:6,padding:"6px 8px",borderLeft:`3px solid ${levelColors[dhStatus]}`}}>
                            <div style={{fontSize:9,color:s.dim}}>ΔH (Ton)</div>
                            <div style={{fontSize:14,fontWeight:700,color:levelColors[dhStatus]}}>{r.DH>=0?"+":""}{r.DH.toFixed(3)}</div>
                            <div style={{fontSize:9,color:s.dim}}>tol ±{preset.tol.DH}</div>
                          </div>
                        </>)}
                      </div>
                    </div>
                  );
                })}
              </div>
            ))}

            {/* Overall */}
            {(()=>{
              const pi=preset.illuminants[0];
              const maxDE=Math.max(...results.comparisons.map(c=>c.illResults[pi].DE));
              const maxDL=Math.max(...results.comparisons.map(c=>Math.abs(c.illResults[pi].DL)));
              const maxDC=Math.max(...results.comparisons.map(c=>Math.abs(c.illResults[pi].DC)));
              const maxDH=Math.max(...results.comparisons.map(c=>Math.abs(c.illResults[pi].DH)));
              const ok=maxDE<=preset.tol.DE&&maxDL<=preset.tol.DL&&maxDC<=preset.tol.DC&&maxDH<=preset.tol.DH;
              return(
                <div style={{background:ok?"linear-gradient(135deg,rgba(34,197,94,0.08),rgba(16,185,129,0.04))":"linear-gradient(135deg,rgba(239,68,68,0.08),rgba(249,115,22,0.04))",border:`1px solid ${ok?"rgba(34,197,94,0.25)":"rgba(239,68,68,0.25)"}`,borderRadius:12,padding:20,textAlign:"center",marginTop:8}}>
                  <div style={{fontFamily:"'Space Grotesk',sans-serif",fontSize:18,fontWeight:700,color:ok?"#4ade80":"#f87171",marginBottom:6}}>
                    {ok?"✅ KANAT FARKI KABUL EDİLEBİLİR":"❌ KANAT FARKI TESPİT EDİLDİ"}
                  </div>
                  <div style={{fontSize:11,color:s.muted}}>
                    {preset.name} • {formulaLabel} • Maks ΔE: {maxDE.toFixed(3)} | ΔL: {maxDL.toFixed(3)} | ΔC: {maxDC.toFixed(3)} | ΔH: {maxDH.toFixed(3)}
                  </div>
                </div>
              );
            })()}
          </div>
        )}
      </div>
    </div>
  );
}
