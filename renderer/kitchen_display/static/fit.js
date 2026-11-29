// Hide trailing items in a list until `box` stops overflowing, then show "+N more".
// Returns false if not even one item (or the empty note) fits.
// body[data-ready] tells the screenshotter layout is final.
function fit(list, box = list) {
  const items = [...list.querySelectorAll(":scope > .item")];
  const more = list.querySelector(":scope > .more");
  const overflows = () => box.scrollHeight > box.clientHeight + 1;
  let hidden = 0;
  while (overflows() && hidden < items.length) {
    items[items.length - 1 - hidden].classList.add("gone");
    hidden++;
    more.textContent = `+${hidden} more`;
    more.classList.remove("gone");
  }
  return !overflows() && (items.length === 0 || hidden < items.length);
}

(async () => {
  await Promise.all([
    document.fonts.load("700 32px Inter"),
    document.fonts.load("italic 400 32px Inter"),
  ]).catch(() => {});
  await document.fonts.ready;
  document.querySelectorAll("[data-fit]").forEach((list) => {
    if (!list.closest("[data-stack]")) fit(list);
  });
  // Stacked sections: shrink droppable sections first, removing them entirely if
  // nothing fits; only then trim the others against the whole stack.
  document.querySelectorAll("[data-stack]").forEach((stack) => {
    stack.querySelectorAll("[data-droppable]").forEach((section) => {
      if (!fit(section.querySelector("[data-fit]"))) section.classList.add("gone");
    });
    stack.querySelectorAll("section:not([data-droppable]) [data-fit]").forEach((list) => fit(list, stack));
  });
  document.body.dataset.ready = "1";
})();
