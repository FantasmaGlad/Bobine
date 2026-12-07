import { edgeFallbackIndex, scrollContainerOf } from "../lists/scrollContainer.ts";
import { pickNeighbor, type Direction } from "./spatialNav.ts";

export const REMOTE_FOCUS_CLASS = "kiosk-remote-focus";

export const REMOTE_SCROLL_TOP_ATTR = "data-remote-scroll-top";

export function selectRemoteTarget(items: HTMLElement[], el: HTMLElement): void {
  for (const it of items) it.classList.toggle(REMOTE_FOCUS_CLASS, it === el);
  el.focus();
  if (el.closest(`[${REMOTE_SCROLL_TOP_ATTR}]`)) {
    (scrollContainerOf(el, (node) => getComputedStyle(node).overflowY) ?? window).scrollTo({ top: 0, behavior: "smooth" });
  } else {
    el.scrollIntoView({ block: "nearest", inline: "center", behavior: "smooth" });
  }
}

export function moveDomFocus2D(selector: string, direction: Direction): void {
  if (typeof document === "undefined") return;
  const items = Array.from(document.querySelectorAll<HTMLElement>(selector)).filter(
    (el) => el.offsetParent !== null && !el.hasAttribute("disabled")
  );
  if (items.length === 0) return;
  const active = document.activeElement as HTMLElement | null;
  let currentIndex = items.findIndex((el) => el.classList.contains(REMOTE_FOCUS_CLASS));
  if (currentIndex < 0 && active) currentIndex = items.indexOf(active);
  if (currentIndex < 0) {
    selectRemoteTarget(items, items[0]);
    return;
  }
  const boxes = items.map((el) => el.getBoundingClientRect());
  const nearest = pickNeighbor(boxes[currentIndex], boxes, direction);
  const target = nearest >= 0 ? items[nearest] : items[edgeFallbackIndex(currentIndex, items.length, direction)];
  if (target) selectRemoteTarget(items, target);
}

export function moveDomFocus(selector: string, direction: 1 | -1): void {
  if (typeof document === "undefined") return;
  const items = Array.from(document.querySelectorAll<HTMLElement>(selector)).filter(
    (el) => el.offsetParent !== null && !el.hasAttribute("disabled")
  );
  if (items.length === 0) return;
  const active = document.activeElement as HTMLElement | null;
  let at = items.findIndex((el) => el.classList.contains(REMOTE_FOCUS_CLASS));
  if (at < 0 && active) at = items.indexOf(active);
  const next = at < 0 ? (direction === 1 ? 0 : items.length - 1) : (at + direction + items.length) % items.length;
  selectRemoteTarget(items, items[next]);
}

export function activateDomFocus(selector: string): void {
  if (typeof document === "undefined") return;
  const items = Array.from(document.querySelectorAll<HTMLElement>(selector)).filter(
    (el) => el.offsetParent !== null && !el.hasAttribute("disabled")
  );
  if (items.length === 0) return;
  const marked = items.find((el) => el.classList.contains(REMOTE_FOCUS_CLASS));
  const active = document.activeElement as HTMLElement | null;
  (marked ?? (active && items.includes(active) ? active : items[0])).click();
}
