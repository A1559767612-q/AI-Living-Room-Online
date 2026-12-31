/** Public browser functions registered by mdh-panel.js. */
interface Window {
  mdhFx: {
    load(code:string): HTMLImageElement | undefined
    preview(code:string): HTMLElement
    draw(ctx:CanvasRenderingContext2D,code:string,phase:number,from:{x:number,y:number},to:{x:number,y:number},size:number):void
  }
  previewTime(milliseconds: number): string
  renderMDH(root: Element, state: object): void
  humanCard(person: object, index: number, current: boolean): HTMLElement
  itemSource(code: string): string
  itemIcon(item: {code?: string, name?: string, permanent?: boolean}): HTMLElement
  unitSprite(path: string): string
}
