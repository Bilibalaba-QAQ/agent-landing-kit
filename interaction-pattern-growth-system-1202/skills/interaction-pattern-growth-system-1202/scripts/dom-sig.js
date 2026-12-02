/* 改动前后逐元素比对：位置、大小、文字有没有变。贴进浏览器控制台或页面脚本工具里用。
   用法（同一个标签页、同一个窗口宽度）：
     1. 打开改动前的页面，等它稳定，执行 domSig.save()            → 记下每个元素的位置、大小、自身文字
     2. 打开改动后的页面，等它稳定，执行 domSig.diff()            → 列出不一样的元素
   预期会变的部分用选择器排除：domSig.save('.presets') / domSig.diff('.presets')
   量之前会先关掉过渡和动画：后台标签页里过渡不走，带高度过渡的块会停在起点，量出来比实际矮。
   结果存在 sessionStorage，同源、同一个标签页里换页面不丢。 */
window.domSig = (() => {
  const still = () => {
    if (document.getElementById('domSigStill')) return;
    const c = document.createElement('style'); c.id = 'domSigStill';
    c.textContent = '*,*::before,*::after{transition:none!important;animation:none!important}';
    document.head.appendChild(c); void document.body.offsetHeight;
  };
  const take = skip => {
    still();
    return [...document.body.querySelectorAll('*')]
      .filter(e => !(skip && e.closest(skip)))
      .map(e => {
        const r = e.getBoundingClientRect();
        const own = e.tagName === 'SCRIPT' || e.tagName === 'STYLE' ? '' : [...e.childNodes].filter(n => n.nodeType === 3).map(n => n.nodeValue.trim()).join('|');
        return `${e.tagName}.${typeof e.className === 'string' ? e.className : ''}#${e.id}[${Math.round(r.left)},${Math.round(r.top)},${Math.round(r.width)},${Math.round(r.height)}]${own}`;
      });
  };
  return {
    save(skip) { const s = take(skip); sessionStorage.setItem('domSig', JSON.stringify(s)); return `记下 ${s.length} 个元素`; },
    diff(skip, show = 20) {
      const a = JSON.parse(sessionStorage.getItem('domSig') || '[]'), b = take(skip), out = [];
      for (let i = 0; i < Math.max(a.length, b.length); i++) if (a[i] !== b[i]) out.push({ i, 改前: (a[i] || '').slice(0, 120), 改后: (b[i] || '').slice(0, 120) });
      return { 改前元素数: a.length, 改后元素数: b.length, 不同: out.length, 明细: out.slice(0, show) };
    },
  };
})();
