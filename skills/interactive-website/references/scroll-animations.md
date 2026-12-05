# Scroll animation recipes

All use GSAP 3 + ScrollTrigger (free) and Lenis. CDN:

```html
<script src="https://cdn.jsdelivr.net/npm/gsap@3/dist/gsap.min.js"></script>
<script src="https://cdn.jsdelivr.net/npm/gsap@3/dist/ScrollTrigger.min.js"></script>
<script src="https://cdn.jsdelivr.net/npm/lenis@1/dist/lenis.min.js"></script>
```

## Setup + reduced motion

```js
document.documentElement.classList.add('js');
gsap.registerPlugin(ScrollTrigger);
const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;

if (!reduce) {
  const lenis = new Lenis({ lerp: 0.1 });
  lenis.on('scroll', ScrollTrigger.update);
  gsap.ticker.add(t => lenis.raf(t * 1000));
  gsap.ticker.lagSmoothing(0);
}
window.addEventListener('load', () => ScrollTrigger.refresh());
```

CSS start states only when JS runs:
```css
.js [data-reveal] { opacity: 0; transform: translateY(40px); }
@media (prefers-reduced-motion: reduce) { .js [data-reveal] { transform: none; } }
```

## Reveal on enter (batched)
```js
ScrollTrigger.batch('[data-reveal]', {
  start: 'top 85%',
  onEnter: els => gsap.to(els, { opacity: 1, y: 0, duration: 0.9, ease: 'power3.out', stagger: 0.08 }),
  once: true,
});
```

## Zero-dependency reveal (IntersectionObserver)
```js
const io = new IntersectionObserver(es => es.forEach(e => {
  if (e.isIntersecting) { e.target.classList.add('in'); io.unobserve(e.target); }
}), { threshold: 0.15 });
document.querySelectorAll('[data-reveal]').forEach(el => io.observe(el));
```
```css
[data-reveal] { transition: opacity .9s cubic-bezier(.2,.7,.2,1), transform .9s cubic-bezier(.2,.7,.2,1); }
.js [data-reveal].in { opacity: 1; transform: none; }
```

## Split text
```js
function splitWords(el) {
  el.innerHTML = el.textContent.trim().split(/\s+/)
    .map(w => `<span class="w"><span>${w}</span></span>`).join(' ');
  return el.querySelectorAll('.w > span');
}
// .w { display:inline-block; overflow:hidden } .w>span { display:inline-block }
gsap.from(splitWords(document.querySelector('.hero h1')), {
  yPercent: 110, duration: 1, ease: 'expo.out', stagger: 0.06, delay: 0.2 });
```
Keep `aria-label` with the full sentence on the heading so screen readers don't read fragments.

## Parallax
```js
if (!reduce) gsap.utils.toArray('[data-speed]').forEach(el => {
  gsap.to(el, { yPercent: -20 * parseFloat(el.dataset.speed), ease: 'none',
    scrollTrigger: { trigger: el.closest('section'), scrub: true } });
});
```

## Pinned step-through
```js
const tl = gsap.timeline({ scrollTrigger: {
  trigger: '.pin', start: 'top top', end: '+=300%', scrub: 1, pin: true } });
gsap.utils.toArray('.pin .step').forEach((s, i) => {
  if (i) tl.from(s, { opacity: 0, y: 60 }).to(s.previousElementSibling, { opacity: 0 }, '<');
});
```
Steps are stacked with `position:absolute; inset:0`.

## Horizontal scroll
```js
const track = document.querySelector('.h-track');
gsap.to(track, { x: () => -(track.scrollWidth - innerWidth), ease: 'none',
  scrollTrigger: { trigger: '.h-wrap', pin: true, scrub: 1,
    end: () => '+=' + (track.scrollWidth - innerWidth), invalidateOnRefresh: true } });
```
On reduced motion / mobile, fall back to `overflow-x:auto; scroll-snap-type:x mandatory`.

## Counters
```js
document.querySelectorAll('[data-count]').forEach(el => {
  const o = { v: 0 };
  gsap.to(o, { v: +el.dataset.count, duration: 2, ease: 'power2.out',
    scrollTrigger: { trigger: el, start: 'top 85%', once: true },
    onUpdate: () => el.textContent = Math.round(o.v).toLocaleString() });
});
```

## Scroll progress bar
```js
gsap.to('.progress', { scaleX: 1, ease: 'none',
  scrollTrigger: { start: 0, end: 'max', scrub: 0.3 } });
// .progress { position:fixed; top:0; left:0; height:3px; width:100%; transform-origin:0 50%; transform:scaleX(0) }
```

## Marquee (CSS only)
```css
.marquee { overflow:hidden; } .marquee__inner { display:flex; width:max-content; animation: mq 30s linear infinite; }
@keyframes mq { to { transform: translateX(-50%); } }  /* duplicate the content once */
@media (prefers-reduced-motion: reduce) { .marquee__inner { animation: none; } }
```

## Magnetic button / tilt card (desktop only)
```js
if (matchMedia('(hover:hover)').matches) document.querySelectorAll('.magnetic').forEach(b => {
  b.addEventListener('mousemove', e => { const r = b.getBoundingClientRect();
    gsap.to(b, { x: (e.clientX - r.left - r.width/2) * .3, y: (e.clientY - r.top - r.height/2) * .3, duration: .3 }); });
  b.addEventListener('mouseleave', () => gsap.to(b, { x: 0, y: 0, duration: .5, ease: 'elastic.out(1,.4)' }));
});
```

## Native CSS scroll-driven (progressive enhancement)
```css
@supports (animation-timeline: view()) {
  .fade-in { animation: fade linear both; animation-timeline: view(); animation-range: entry 0% cover 30%; }
  @keyframes fade { from { opacity: 0; transform: translateY(40px); } }
}
```

## Responsive control
```js
ScrollTrigger.matchMedia({
  '(min-width: 800px)': () => { /* pin + horizontal */ },
  '(max-width: 799px)': () => { /* simple reveals only */ },
});
```
