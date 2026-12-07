#!/usr/bin/env python3
"""Build the standalone encrypted web app from hiking-app/index.html.

Usage: python3 build.py
Reads  ../hiking-app/index.html
Writes ./index.html
"""
import os
from datetime import datetime

BASE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(BASE, "..", "hiking-app", "index.html"), encoding="utf-8").read()

LOCK_CSS = r'''
/* ── 암호 잠금 ── */
.lockwrap{display:none;position:fixed;inset:0;z-index:200;background:var(--bg);align-items:center;justify-content:center;padding:24px;overflow-y:auto}
body.locked .lockwrap{display:flex}
body.locked .app-shell,body.locked .fab,body.locked .bottom-nav{display:none!important}
.lockcard{width:100%;max-width:330px;text-align:center}
.lockicon{font-size:54px;line-height:1}
.lockcard h1{font-family:'Jua','Pretendard',sans-serif;font-size:24px;margin:8px 0 4px;font-weight:400}
#lockMsg{font-size:12.5px;color:var(--muted);margin-bottom:14px}
.lockinput{width:100%;border:1.5px solid var(--line);background:var(--card);color:var(--ink);border-radius:12px;padding:11px 12px;font-size:15px;font-family:inherit;margin-bottom:8px;outline:none}
.lockinput:focus{border-color:var(--green)}
.lockbtn{margin-top:4px}
.lockerr{color:var(--danger);font-size:12px;min-height:16px;margin-top:8px}
.locknote{font-size:10.5px;color:var(--muted);line-height:1.65;margin-top:12px}
.locktools{margin-top:14px;display:flex;flex-direction:column;gap:10px}
.locktools button{background:none;border:none;font-size:12px;color:var(--muted);text-decoration:underline;font-family:inherit;cursor:pointer}
.hero-lock{position:absolute;top:12px;right:12px;z-index:2;border:none;background:rgba(255,255,255,0.18);color:#fff;width:34px;height:34px;border-radius:11px;font-size:15px;cursor:pointer}
'''

LOCK_HTML = r'''
<div class="lockwrap" id="lockWrap">
  <div class="lockcard">
    <div class="lockicon">🥾</div>
    <h1>몽글 산행수첩</h1>
    <p id="lockMsg">암호를 입력하면 기록이 열려요.</p>
    <div id="lockSetup" hidden>
      <input class="lockinput" id="pw1" type="password" placeholder="새 암호 (6자 이상)" autocomplete="new-password">
      <input class="lockinput" id="pw2" type="password" placeholder="한 번 더 입력" autocomplete="new-password">
    </div>
    <div id="lockLogin">
      <input class="lockinput" id="pw" type="password" placeholder="암호" autocomplete="current-password">
    </div>
    <button class="btn btn-primary btn-full lockbtn" id="unlockBtn" type="button">열기</button>
    <p class="lockerr" id="lockErr"></p>
    <p class="locknote">기록은 이 기기에 AES-256-GCM으로 암호화되어 저장돼요.<br>서버로 보내지 않고, 암호를 잊으면 되돌릴 수 없어요.</p>
    <div class="locktools">
      <button type="button" id="restoreBtn">암호화 백업 파일 열기</button>
      <button type="button" id="wipeBtn">이 기기의 기록 모두 지우기</button>
      <input type="file" id="restoreFile" accept=".json,application/json" style="display:none">
    </div>
  </div>
</div>
'''

STORAGE = r'''window.__staticApp = true;
var REAL = window.localStorage;
var mem = {};
var vkey = null;
var saveTimer = null;
var restorePack = null;
var LS = {
  get length(){ return Object.keys(mem).length; },
  key: function(i){ return Object.keys(mem)[i] || null; },
  getItem: function(k){ return Object.prototype.hasOwnProperty.call(mem, k) ? mem[k] : null; },
  setItem: function(k, v){ mem[k] = String(v); scheduleSave(); },
  removeItem: function(k){ delete mem[k]; scheduleSave(); }
};
function el(id){ return document.getElementById(id); }
'''

VAULT_JS = r'''
/* ════════════════ 암호화 저장소 ════════════════ */
function b64(buf){
  var b = new Uint8Array(buf), s = "";
  for(var i=0;i<b.length;i++) s += String.fromCharCode(b[i]);
  return btoa(s);
}
function ub64(str){
  var bin = atob(str), u = new Uint8Array(bin.length);
  for(var i=0;i<bin.length;i++) u[i] = bin.charCodeAt(i);
  return u;
}
function deriveKey(pw, salt, iter){
  return crypto.subtle.importKey("raw", new TextEncoder().encode(pw), "PBKDF2", false, ["deriveKey"])
    .then(function(kb){
      return crypto.subtle.deriveKey(
        {name:"PBKDF2", salt: salt, iterations: iter, hash:"SHA-256"},
        kb, {name:"AES-GCM", length:256}, false, ["encrypt","decrypt"]);
    });
}
function encJSON(key, obj){
  var iv = crypto.getRandomValues(new Uint8Array(12));
  return crypto.subtle.encrypt({name:"AES-GCM", iv:iv}, key, new TextEncoder().encode(JSON.stringify(obj)))
    .then(function(ct){ return {iv: b64(iv), ct: b64(ct)}; });
}
function decJSON(key, o){
  return crypto.subtle.decrypt({name:"AES-GCM", iv: ub64(o.iv)}, key, ub64(o.ct))
    .then(function(pt){ return JSON.parse(new TextDecoder().decode(pt)); });
}
function scheduleSave(){
  if(!vkey) return;
  if(saveTimer) clearTimeout(saveTimer);
  saveTimer = setTimeout(function(){ saveTimer = null; persistNow(); }, 400);
}
function persistNow(){
  if(!vkey) return Promise.resolve();
  var snapshot = JSON.parse(JSON.stringify(mem));
  return encJSON(vkey, snapshot).then(function(pack){
    REAL.setItem("mg_hiking_data", JSON.stringify(pack));
  }).catch(function(){});
}
function lockNow(){
  if(saveTimer){ clearTimeout(saveTimer); saveTimer = null; }
  persistNow().then(function(){ location.reload(); });
}
function todayKey(){
  var d = new Date();
  return d.getFullYear() + String(d.getMonth()+1).padStart(2,"0") + String(d.getDate()).padStart(2,"0");
}
function vaultToast(msg){
  var t = document.getElementById("toast");
  if(!t) return;
  t.textContent = msg;
  t.classList.add("show");
  clearTimeout(t._t);
  t._t = setTimeout(function(){ t.classList.remove("show"); }, 2200);
}
function exportVault(){
  try{
    var meta = JSON.parse(REAL.getItem("mg_hiking_meta") || "null");
    var data = JSON.parse(REAL.getItem("mg_hiking_data") || "null");
    if(!meta || !data){ vaultToast("백업할 기록이 없어요"); return; }
    var blob = new Blob([JSON.stringify({v:1, meta:meta, data:data})], {type:"application/json"});
    var url = URL.createObjectURL(blob);
    var a = document.createElement("a");
    a.href = url;
    a.download = "몽글산행수첩_백업_" + todayKey() + ".json";
    document.body.appendChild(a);
    a.click();
    setTimeout(function(){
      try{ document.body.removeChild(a); }catch(e){}
      try{ URL.revokeObjectURL(url); }catch(e){}
    }, 3000);
    vaultToast("암호화 백업 파일을 만들었어요 🔐");
  }catch(e){
    vaultToast("백업을 만들지 못했어요");
  }
}
function enterApp(){
  document.body.classList.remove("locked");
  var lw = el("lockWrap");
  if(lw) lw.style.display = "none";
  if(window.__mongleBoot) window.__mongleBoot();
}
function startLock(){
  document.body.classList.add("locked");
  if(!window.crypto || !window.crypto.subtle){
    el("lockMsg").textContent = "이 브라우저에서는 암호화를 쓸 수 없어요. https 주소로 열어 주세요.";
    el("unlockBtn").disabled = true;
    return;
  }
  var meta = null;
  try{ meta = JSON.parse(REAL.getItem("mg_hiking_meta") || "null"); }catch(e){}
  if(!meta){
    el("lockLogin").hidden = true;
    el("lockSetup").hidden = false;
    el("lockMsg").textContent = "처음이네요. 기록을 잠글 암호를 정해 주세요.";
  }
  el("restoreBtn").addEventListener("click", function(){ el("restoreFile").click(); });
  el("restoreFile").addEventListener("change", function(){
    var f = this.files && this.files[0];
    if(!f) return;
    f.text().then(function(txt){
      try{
        var pack = JSON.parse(txt);
        if(!pack || !pack.meta || !pack.data) throw new Error("bad");
        restorePack = pack;
        el("lockMsg").textContent = "백업 파일의 암호를 입력해 주세요.";
        el("lockErr").textContent = "";
      }catch(e){
        el("lockErr").textContent = "백업 파일을 읽을 수 없어요.";
      }
    });
    this.value = "";
  });
  el("unlockBtn").addEventListener("click", function(){
    el("lockErr").textContent = "";
    var btn = el("unlockBtn");
    btn.disabled = true;
    btn.textContent = "여는 중…";
    var finish = function(){ btn.disabled = false; btn.textContent = "열기"; };
    if(restorePack){
      var rmeta = restorePack.meta;
      deriveKey(el("pw").value, ub64(rmeta.salt), rmeta.iter).then(function(rk){
        return decJSON(rk, rmeta.check).then(function(){
          return decJSON(rk, restorePack.data).then(function(rmem){
            REAL.setItem("mg_hiking_meta", JSON.stringify(rmeta));
            REAL.setItem("mg_hiking_data", JSON.stringify(restorePack.data));
            mem = rmem || {};
            vkey = rk;
            restorePack = null;
            enterApp();
            finish();
          });
        });
      }).catch(function(){ el("lockErr").textContent = "암호가 맞지 않아요."; finish(); });
      return;
    }
    if(!meta){
      var p1 = el("pw1").value, p2 = el("pw2").value;
      if(p1.length < 6){ el("lockErr").textContent = "암호는 6자 이상으로 정해 주세요."; finish(); return; }
      if(p1 !== p2){ el("lockErr").textContent = "두 암호가 달라요."; finish(); return; }
      var salt = crypto.getRandomValues(new Uint8Array(16));
      var iter = 250000;
      deriveKey(p1, salt, iter).then(function(key){
        return encJSON(key, {ok:1}).then(function(check){
          return encJSON(key, {}).then(function(empty){
            REAL.setItem("mg_hiking_meta", JSON.stringify({v:1, salt:b64(salt), iter:iter, check:check}));
            REAL.setItem("mg_hiking_data", JSON.stringify(empty));
            mem = {};
            vkey = key;
            enterApp();
            finish();
          });
        });
      }).catch(function(){ el("lockErr").textContent = "암호를 설정하지 못했어요."; finish(); });
      return;
    }
    deriveKey(el("pw").value, ub64(meta.salt), meta.iter).then(function(key){
      return decJSON(key, meta.check).then(function(){
        var data = null;
        try{ data = JSON.parse(REAL.getItem("mg_hiking_data") || "null"); }catch(e){}
        var p = (data && data.ct) ? decJSON(key, data) : Promise.resolve({});
        return p.then(function(loaded){
          mem = loaded || {};
          vkey = key;
          enterApp();
          finish();
        });
      });
    }).catch(function(){ el("lockErr").textContent = "암호가 맞지 않아요."; finish(); });
  });
}
'''

BOOT_JS = r'''
/* ════════════════ 시작 ════════════════ */
(function(){
  startLock();
  var lb = el("lockBtn");
  if(lb) lb.addEventListener("click", lockNow);
  var vb = el("vaultBtn");
  if(vb) vb.addEventListener("click", exportVault);
  var wb = el("wipeBtn");
  var wipeArmed = false;
  if(wb) wb.addEventListener("click", function(){
    if(!wipeArmed){
      wipeArmed = true;
      wb.textContent = "정말 모두 지울까요? 한 번 더 누르면 삭제돼요";
      return;
    }
    try{ REAL.clear(); }catch(e){}
    wb.textContent = "지웠어요. 잠시 후 새로 시작합니다";
    setTimeout(function(){ location.reload(); }, 700);
  });
})();
'''

# 1) lock CSS
src = src.replace("</style>", LOCK_CSS + "\n</style>", 1)
# 2) lock markup
src = src.replace('<body>\n<div class="app-shell">', '<body>\n' + LOCK_HTML + '\n<div class="app-shell">', 1)
# 3) hero lock button
src = src.replace('<header class="hero">', '<header class="hero">\n    <button class="hero-lock" id="lockBtn" type="button" aria-label="잠그기">🔒</button>', 1)
# 4) vault backup button in the gear tab
old_btn = '<button class="btn btn-soft" id="exportJsonBtn" type="button">⬇️ 백업 내보내기</button>'
if old_btn not in src:
    raise SystemExit("export button not found")
src = src.replace(
    old_btn,
    old_btn + '\n        <button class="btn btn-soft" id="vaultBtn" type="button">🔐 암호화 백업</button>',
    1
)
# 5) storage shim at the top of the app script
anchor_script = "<script>\n(function() {"
if anchor_script not in src:
    raise SystemExit("app script start not found")
src = src.replace(anchor_script, "<script>\n" + STORAGE + "\n(function() {", 1)
# 6) app localStorage -> encrypted in-memory store (script block only)
head, sep, tail = src.partition("<script>")
tail = tail.replace("localStorage.", "LS.")
src = head + sep + tail
# 7) boot hook instead of running before unlock
old_init = "  resetForm(todayStr);\n  refreshAll();\n})();"
if old_init not in src:
    raise SystemExit("app init block not found")
src = src.replace(
    old_init,
    "  window.__mongleBoot = function() {\n"
    "    loadOpts();\n"
    "    renderOptionChips();\n"
    "    renderScoreRows();\n"
    "    resetForm(todayStr);\n"
    "    refreshAll();\n"
    "  };\n})();",
    1
)
# 8) static build: restaurant lookup without a backend
old_lookup = "    var resBox = document.getElementById('foodResults');\n    resBox.innerHTML = '<div style=\"font-size:12.5px;color:var(--muted);padding:6px 2px;\"><span class=\"spin\"></span> 찾아보는 중…</div>';"
if old_lookup not in src:
    raise SystemExit("lookup block not found")
src = src.replace(
    old_lookup,
    "    var resBox = document.getElementById('foodResults');\n"
    "    if (window.__staticApp) {\n"
    "      var naverUrl = 'https://map.naver.com/p/search/' + encodeURIComponent(q);\n"
    "      resBox.innerHTML = '<a class=\"btn btn-soft btn-sm\" href=\"' + naverUrl + '\" target=\"_blank\" rel=\"noopener\">네이버지도에서 「' + esc(q) + '」 검색</a>';\n"
    "      document.getElementById('foodManual').style.display = 'block';\n"
    "      return;\n"
    "    }\n"
    "    resBox.innerHTML = '<div style=\"font-size:12.5px;color:var(--muted);padding:6px 2px;\"><span class=\"spin\"></span> 찾아보는 중…</div>';",
    1
)
# 9) vault + boot at the end of the script
src = src.replace("</script>\n</body>", VAULT_JS + "\n" + BOOT_JS + "\n</script>\n</body>", 1)

BUILD = datetime.now().strftime("%Y%m%d%H%M%S")
src = src.replace("</head>", '<meta name="mg-build" content="' + BUILD + '">\n</head>', 1)
CHECK = """
<script>
(function(){
  try{
    if(location.search.indexOf("_r=") >= 0) return;
    var local = document.querySelector('meta[name="mg-build"]').content;
    fetch("index.html?chk=" + Date.now(), {cache:"no-store"}).then(function(r){ return r.text(); }).then(function(t){
      var m = t.match(/name="mg-build" content="([^"]+)"/);
      if(m && m[1] !== local){ location.replace(location.pathname + "?_r=" + Date.now()); }
    }).catch(function(){});
  }catch(e){}
})();
</script>
"""
src = src.replace("</body>", CHECK + "</body>", 1)
open(os.path.join(BASE, "index.html"), "w", encoding="utf-8").write(src)
print("wrote", os.path.join(BASE, "index.html"), len(src), "chars")
