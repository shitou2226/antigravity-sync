let platform='agy',catalog=[],warning='';
const details={agy:'启停前请退出反重力。社区项目可查看源码',codex:'通过 Codex CLI 管理，在线目录来自 OpenAI',dsh:'复制包名，到 DSH 市场核对来源并安装'};
function paint(){
 const items=catalog.filter(x=>(!$('local').checked||x.installed)&&[x.name,x.key,x.url].join(' ').toLowerCase().includes($('query').value.trim().toLowerCase()));
 $('hint').textContent=items.length+' 项  ·  '+(warning||details[platform]);
 $('cards').replaceChildren();
 for(const x of items){
  const card=document.createElement('article');
  function add(tag,text,cls,parent=card){const el=document.createElement(tag);el.textContent=text;el.className=cls;parent.append(el);return el}
  const head=add('div','','between');
  add('span',x.name,'pluginName',head).title=x.name;
  add('small',x.status,x.installed?'pill mint':'pill',head);
  add('div',platform==='agy'&&x.url.startsWith('https://github.com/')?x.url.slice(19):x.key,'muted pluginKey');
  const foot=add('div','','line');
  if(x.url)add('button','来源 ↗','text',foot).onclick=()=>call('source',x.url).catch(e=>toast(e.message));
  if(platform==='dsh')add('button','复制包名','btn thin',foot).onclick=async()=>{
   const t=document.createElement('textarea');t.value=x.key;card.append(t);t.select();const ok=document.execCommand('copy');t.remove();toast(ok?'已复制 '+x.key:'请手动复制包名')
  };
  for(const action of x.ops)add('button',action,(action==='安装'||action==='启用')?'btn thin accent':'btn thin',foot).onclick=()=>ask(action+' '+x.key+'？',platform==='agy'?(action==='安装'?'从 '+x.url+' 获取最新稳定版并安装，请确认来源可信。':'移动插件目录并保留文件，重启反重力后生效。'):'核对来源后由 Codex CLI 执行。完成后重启 Codex。',()=>work('正在'+action+'…',async()=>{
    await call('plugin',platform,x.key,action);results={};await load();await fetchRows(false);toast(action+'完成')
  }));
  $('cards').append(card)
 }
 if(!items.length){const empty=document.createElement('div');empty.className='market-empty';empty.textContent='未找到匹配项，可更换关键词或取消「仅本机」。';$('cards').append(empty)}
}
async function fetchRows(remote){
 const q=$('query').value;
 $('hint').textContent=remote?'正在读取在线目录…':'正在读取本机插件…';
 let r;try{r=await call('catalog',platform,platform==='agy'&&remote?q:'',remote)}catch(e){warning=e.message;paint();throw e}
 catalog=r.rows;warning=r.warning;paint();
 info(({agy:'反重力',codex:'Codex',dsh:'DeepSeek Harness'})[platform]+' · '+(remote?'在线搜索完成':'本机目录已载入'))
}
function switchTab(p){
 if(busy||!data)return;
 clearTimeout(timer);$('notice').style.display='none';show(false);$('home').hidden=true;$('overview').classList.remove('active');$('market').classList.add('active');$('store').hidden=false;
 platform=p;$('local').checked=false;$('query').value='';$('cards').replaceChildren();catalog=[];
 for(const b of $('platforms').children)b.classList.toggle('active',b.dataset.p===p);
 work('正在读取插件…',()=>fetchRows(false))
}
$('market').onclick=()=>switchTab(platform);
for(const b of $('platforms').children)b.onclick=()=>switchTab(b.dataset.p);
$('search').onsubmit=e=>{e.preventDefault();work('正在搜索…',()=>fetchRows(true))};
$('query').oninput=$('local').onchange=paint;
for(const mode of ['zh','en'])$(mode).onclick=()=>work('正在校验同版本资源并备份…',async()=>{
 await call('language',mode);results={};await load();if(mode==='zh')chosen.add('zh');
 const msg=mode==='en'?'已恢复英文，后台将跳过汉化。':'简体中文已就绪。';
 toast(msg);info(msg+'重启反重力后生效。')
});