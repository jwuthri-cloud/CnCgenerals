// Small DOM helpers of the match HUD. Updates write only what changed, so that the browser does
// no layout work for a frame in which nothing on the HUD moved.

/** The command grid carries this attribute, set to the controller revision it was built for. */
export const GRID_REVISION_ATTRIBUTE = 'data-revision';
export const GRID_SELECTOR = '.play-grid';

export function element<K extends keyof HTMLElementTagNameMap>(tag: K, className: string, text?: string): HTMLElementTagNameMap[K] {
  const node = document.createElement(tag);
  node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

export function button(className: string, text?: string): HTMLButtonElement {
  const node = element('button', className, text);
  node.type = 'button';
  return node;
}

export function setText(node: HTMLElement, text: string): void {
  if (node.textContent !== text) node.textContent = text;
}

export function setAttribute(node: HTMLElement, name: string, value: string | null): void {
  if (value === null) {
    if (node.hasAttribute(name)) node.removeAttribute(name);
  } else if (node.getAttribute(name) !== value) {
    node.setAttribute(name, value);
  }
}

export function setHidden(node: HTMLElement, hidden: boolean): void {
  if (node.hidden !== hidden) node.hidden = hidden;
}

export function setWidthPercent(node: HTMLElement, fraction: number): void {
  const width = `${(fraction * 100).toFixed(1)}%`;
  if (node.style.width !== width) node.style.width = width;
}

/** Do the children of `container` carry exactly these keys, in this order? */
export function hasKeys(container: HTMLElement, keys: readonly string[]): boolean {
  const children = container.children;
  if (children.length !== keys.length) return false;
  for (let i = 0; i < keys.length; i++) {
    if ((children[i] as HTMLElement).dataset.key !== keys[i]) return false;
  }
  return true;
}

/**
 * Makes the children of `container` match `items`: a child is kept (and only updated) while its
 * key stays in the list, created for a new key, and removed for a key that is gone.
 */
export function syncChildren<T>(
  container: HTMLElement,
  items: readonly T[],
  keyOf: (item: T) => string,
  create: (item: T) => HTMLElement,
  update: (node: HTMLElement, item: T) => void,
): void {
  const existing = new Map<string, HTMLElement>();
  for (const child of Array.from(container.children)) {
    const key = (child as HTMLElement).dataset.key;
    if (key === undefined) throw new Error('syncChildren: a child has no data-key');
    existing.set(key, child as HTMLElement);
  }
  items.forEach((item, position) => {
    const key = keyOf(item);
    let node = existing.get(key);
    if (node === undefined) {
      node = create(item);
      node.dataset.key = key;
    } else {
      existing.delete(key);
    }
    update(node, item);
    if (container.children[position] !== node) container.insertBefore(node, container.children[position] ?? null);
  });
  for (const stale of existing.values()) stale.remove();
}

export function context2d(canvas: HTMLCanvasElement): CanvasRenderingContext2D {
  const ctx = canvas.getContext('2d');
  if (ctx === null) throw new Error('match HUD: the 2D canvas context is not available');
  return ctx;
}

/**
 * Pointer capture keeps a drag going when the pointer leaves the element. An event made by a
 * script names a pointer the browser does not know, and capture then throws NotFoundError; such
 * a drag goes on without capture and ends with the pointerup the script sends.
 */
export function capturePointer(target: Element, pointerId: number): void {
  try {
    target.setPointerCapture(pointerId);
  } catch (error) {
    if (!(error instanceof DOMException && error.name === 'NotFoundError')) throw error;
  }
}
