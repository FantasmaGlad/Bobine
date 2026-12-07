"use client";

import { useEffect } from "react";
import { pickEntryPoint, pickNeighbor, type Direction } from "@/lib/input/spatialNav";

const NATIVE_FOCUSABLE =
  'a[href], button, input:not([type="hidden"]), select, textarea, summary, [tabindex]:not([tabindex="-1"]), [role="button"], [role="tab"], [role="option"], [role="menuitem"], [contenteditable="true"]';

const MODAL_SELECTOR = '[role="dialog"], .modal-content, .detail-drawer, .telemetry-drawer, .sheet-panel';

export const DPAD_MODE_ATTRIBUTE = "data-input-mode";

function isTextEntry(el: HTMLElement): boolean {
  if (el.isContentEditable) return true;
  const tag = el.tagName;
  if (tag === "TEXTAREA" || tag === "SELECT") return true;
  if (tag !== "INPUT") return false;
  const type = (el as HTMLInputElement).type;
  return !["button", "submit", "reset", "checkbox", "radio", "range", "color", "file", "image"].includes(type);
}

function isVisible(el: HTMLElement): boolean {
  if (el.hasAttribute("disabled") || el.getAttribute("aria-hidden") === "true") return false;
  const rect = el.getBoundingClientRect();
  if (rect.width < 2 || rect.height < 2) return false;
  const style = getComputedStyle(el);
  return style.visibility !== "hidden" && style.display !== "none" && style.pointerEvents !== "none";
}

function pointerRoots(scope: ParentNode, nativeFocusables: Set<HTMLElement>): HTMLElement[] {
  const found: HTMLElement[] = [];
  const all = scope.querySelectorAll<HTMLElement>("div, li, span, article, section, label, img, tr");
  for (const el of all) {
    if (nativeFocusables.has(el)) continue;
    const rect = el.getBoundingClientRect();
    if (rect.width < 24 || rect.height < 16) continue;
    if (rect.bottom < -window.innerHeight || rect.top > window.innerHeight * 2) continue;
    if (getComputedStyle(el).cursor !== "pointer") continue;
    const parent = el.parentElement;
    if (parent && getComputedStyle(parent).cursor === "pointer") continue;
    if (el.querySelector(NATIVE_FOCUSABLE)) continue;
    found.push(el);
  }
  return found;
}

function collectCandidates(): HTMLElement[] {
  const modals = Array.from(document.querySelectorAll<HTMLElement>(MODAL_SELECTOR)).filter(isVisible);
  const scope: ParentNode = modals.length > 0 ? modals[modals.length - 1] : document;
  const native = Array.from(scope.querySelectorAll<HTMLElement>(NATIVE_FOCUSABLE)).filter(isVisible);
  const nativeSet = new Set(native);
  const pointer = pointerRoots(scope, nativeSet).filter(isVisible);
  return [...native, ...pointer];
}

function focusElement(el: HTMLElement) {
  if (!el.matches(NATIVE_FOCUSABLE)) el.setAttribute("tabindex", "-1");
  el.focus({ preventScroll: true });
  el.scrollIntoView({ block: "nearest", inline: "nearest", behavior: "smooth" });
}

const DIRECTIONS: Record<string, Direction> = {
  ArrowLeft: "left",
  ArrowRight: "right",
  ArrowUp: "up",
  ArrowDown: "down",
};

const ACTIVATION_KEYS = ["Enter", " ", "Select", "Ok"];
const NATIVE_ACTIVATION_TAGS = ["BUTTON", "A", "INPUT", "SELECT", "SUMMARY", "TEXTAREA"];

function isOnScreen(el: HTMLElement): boolean {
  const r = el.getBoundingClientRect();
  return r.bottom > 0 && r.top < window.innerHeight && r.right > 0 && r.left < window.innerWidth;
}

function keepsArrow(target: HTMLElement | null, direction: Direction): boolean {
  if (target && isTextEntry(target)) return true;
  const isRange = target instanceof HTMLInputElement && target.type === "range";
  return isRange && (direction === "left" || direction === "right");
}

function focusedCandidate(candidates: HTMLElement[]): HTMLElement | undefined {
  const active = document.activeElement as HTMLElement | null;
  if (!active || active === document.body) return undefined;
  return candidates.find((c) => c === active || c.contains(active));
}

function enterPage(e: KeyboardEvent, candidates: HTMLElement[]) {
  const onScreen = candidates.filter(isOnScreen);
  const pool = onScreen.length > 0 ? onScreen : candidates;
  const entry = pickEntryPoint(pool.map((c) => c.getBoundingClientRect()));
  if (entry < 0) return;
  e.preventDefault();
  focusElement(pool[entry]);
}

function moveFocus(e: KeyboardEvent, direction: Direction) {
  if (keepsArrow(e.target as HTMLElement | null, direction)) return;
  const candidates = collectCandidates();
  if (candidates.length === 0) return;
  document.documentElement.setAttribute(DPAD_MODE_ATTRIBUTE, "remote");
  const current = focusedCandidate(candidates);
  if (!current) {
    enterPage(e, candidates);
    return;
  }
  const next = pickNeighbor(current.getBoundingClientRect(), candidates.map((c) => c.getBoundingClientRect()), direction);
  if (next < 0) return;
  e.preventDefault();
  focusElement(candidates[next]);
}

function activate(e: KeyboardEvent) {
  const target = e.target as HTMLElement | null;
  if (!target || target === document.body || isTextEntry(target)) return;
  if (NATIVE_ACTIVATION_TAGS.includes(target.tagName)) return;
  if (e.key === " " && target.getAttribute("role") !== "button" && !target.hasAttribute("tabindex")) return;
  e.preventDefault();
  target.click();
}

function onKeyDown(e: KeyboardEvent) {
  if (e.defaultPrevented || e.ctrlKey || e.metaKey || e.altKey) return;
  const direction = DIRECTIONS[e.key];
  if (direction) moveFocus(e, direction);
  else if (ACTIVATION_KEYS.includes(e.key)) activate(e);
}

export function useDpadNavigation(enabled = true) {
  useEffect(() => {
    if (!enabled) return;
    const root = document.documentElement;
    const onPointer = () => root.removeAttribute(DPAD_MODE_ATTRIBUTE);

    window.addEventListener("keydown", onKeyDown);
    window.addEventListener("mousedown", onPointer, true);
    window.addEventListener("touchstart", onPointer, true);
    return () => {
      window.removeEventListener("keydown", onKeyDown);
      window.removeEventListener("mousedown", onPointer, true);
      window.removeEventListener("touchstart", onPointer, true);
      root.removeAttribute(DPAD_MODE_ATTRIBUTE);
    };
  }, [enabled]);
}
