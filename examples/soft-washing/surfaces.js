  /* the four surfaces: the same steps are shown for each, only the words change */
  const SURFACES = {
    stucco: { name: "Stucco walls", lede: "Walls, eaves and soffits, washed at a pressure stucco can take.",
      plants: "Soaked with plain water before the cleaner goes on, and again after the rinse.",
      cleaner: "Applied low and left to sit a few minutes, so the growth loosens on its own.",
      watch: "Cracks, loose paint and soft spots, marked before any water goes on.",
      rinse: "From the top down at low pressure, then a check in the sun for missed spots." },
    lanai: { name: "Lanai screens", lede: "Mesh and frames, rinsed gently so the screen is not torn or bent.",
      plants: "Shrubs and plants around the cage are covered or soaked first.",
      cleaner: "Applied by hand with a low-pressure wand, mesh first.",
      watch: "Torn mesh, loose frames and weak seams, noted on the quote before we start.",
      rinse: "A gentle rinse from the top of the cage down, then the plants soaked again." },
    fence: { name: "Fences", lede: "Block and stucco fences with algae or mildew on the face.",
      plants: "The lawn and beds along the fence get a good soak first.",
      cleaner: "Applied to the whole run, then left to work on the block.",
      watch: "Cracked caps, loose coping and white salt marks, flagged before we start.",
      rinse: "From the top of the run down, so dirty water never runs over a section already done." },
    sale: { name: "Pre-sale prep", lede: "A clean exterior before a listing, or before storm season.",
      plants: "Soaked first, the same as on every job.",
      cleaner: "Applied across the whole exterior, one side at a time.",
      watch: "Anything a buyer's inspector would mention, written on the quote.",
      rinse: "A full rinse, then a walk around the house in the sun to check it." }
  };
  const tabs = [...document.querySelectorAll('.finder-tabs button')];
  const show = k => {
    const s = SURFACES[k];
    document.getElementById('fp-name').textContent = s.name;
    document.getElementById('fp-lede').textContent = s.lede;
    document.querySelectorAll('[data-f]').forEach(d => d.textContent = s[d.dataset.f]);
    tabs.forEach(b => b.setAttribute('aria-pressed', String(b.dataset.k === k)));
  };
  tabs.forEach(b => b.addEventListener('click', () => show(b.dataset.k)));
  show('stucco');
