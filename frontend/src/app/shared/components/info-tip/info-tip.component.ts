import { CommonModule } from '@angular/common';
import { Component, HostListener, Input, signal } from '@angular/core';

@Component({
  selector: 'app-info-tip',
  standalone: true,
  imports: [CommonModule],
  template: `
    <span
      class="info-tip-badge"
      tabindex="0"
      role="note"
      [attr.aria-label]="(titulo ? titulo + ': ' : '') + texto"
      (mouseenter)="mostrar($event)"
      (mouseleave)="ocultar()"
      (focus)="mostrar($event)"
      (blur)="ocultar()"
      (click)="absorverClique($event)"
    >
      i
    </span>

    @if (visivel()) {
      <div
        class="info-tip-floating-card"
        [class.below]="exibirAbaixo()"
        [style.left.px]="posX()"
        [style.top.px]="posY()"
        role="tooltip"
      >
        @if (titulo) {
          <strong class="info-tip-title">{{ titulo }}</strong>
        }
        <p class="info-tip-body">{{ texto }}</p>
        @if (formula) {
          <code class="info-tip-formula">{{ formula }}</code>
        }
      </div>
    }
  `,
})
export class InfoTipComponent {
  @Input({ required: true }) texto!: string;
  @Input() titulo?: string;
  @Input() formula?: string;

  readonly visivel = signal<boolean>(false);
  readonly posX = signal<number>(0);
  readonly posY = signal<number>(0);
  readonly exibirAbaixo = signal<boolean>(false);

  @HostListener('window:scroll')
  aoRolar(): void {
    if (this.visivel()) {
      this.visivel.set(false);
    }
  }

  mostrar(event: Event): void {
    const el = event.currentTarget as HTMLElement | null;
    if (!el || typeof window === 'undefined') return;

    const rect = el.getBoundingClientRect();
    const margem = 12;
    const larguraMax = Math.min(320, window.innerWidth - margem * 2);
    const metade = larguraMax / 2;
    const centroX = rect.left + rect.width / 2;
    const clampedX = Math.min(
      Math.max(centroX, margem + metade),
      window.innerWidth - margem - metade
    );
    const abaixo = rect.top < 170;

    this.posX.set(clampedX);
    this.posY.set(abaixo ? rect.bottom + 8 : rect.top - 8);
    this.exibirAbaixo.set(abaixo);
    this.visivel.set(true);
  }

  ocultar(): void {
    this.visivel.set(false);
  }

  absorverClique(event: Event): void {
    event.preventDefault();
    event.stopPropagation();
  }
}
