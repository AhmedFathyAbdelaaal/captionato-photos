import { CommonModule } from '@angular/common';
import {
  Component,
  OnDestroy,
  OnInit,
  ViewChild,
  signal,
  computed,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, RouterLink } from '@angular/router';

import { GalleryDetail, Photo } from '../models';
import { ApiService } from '../services/api.service';
import { AuthService } from '../services/auth.service';
import { ThemeService } from '../services/theme.service';
import { TurnstileComponent } from '../components/turnstile.component';
import { CommentsComponent } from '../components/comments.component';
import { LightboxComponent } from '../components/lightbox.component';
import { PhotoStatsComponent } from '../components/photo-stats.component';
import { RevealDirective } from '../components/reveal.directive';
import { PhotoComponent } from '../components/photo.component';

@Component({
  selector: 'app-gallery-detail',
  standalone: true,
  imports: [
    CommonModule,
    FormsModule,
    RouterLink,
    TurnstileComponent,
    LightboxComponent,
    RevealDirective,
    PhotoComponent,
    PhotoStatsComponent,
    CommentsComponent,
  ],
  template: `
    <div class="wrap" *ngIf="gallery() as g">
      <header class="head">
        <h1>{{ g.name }}</h1>
        <div class="accent-rule"></div>
        <p *ngIf="g.description">{{ g.description }}</p>
        <div class="head-actions" *ngIf="(g.download_all_url && !g.locked) || g.share_enabled">
          <a
            class="action"
            *ngIf="g.download_all_url && !g.locked"
            [href]="api.imageUrl(g.download_all_url)"
            [attr.download]="g.slug + '.zip'"
          >
            ↓ Download all <span class="mono">{{ g.photos.length }}</span>
          </a>
          <button class="action" type="button" *ngIf="g.share_enabled" (click)="share(g)">
            <svg viewBox="0 0 24 24" width="15" height="15" aria-hidden="true">
              <path
                d="M12 3v12M7.5 7.5 12 3l4.5 4.5M5 12v7a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-7"
                fill="none" stroke="currentColor" stroke-width="2"
                stroke-linecap="round" stroke-linejoin="round"
              />
            </svg>
            {{ shareLabel() }}
          </button>
        </div>
        <span class="sr-only" role="status">{{ shareLabel() === 'Share' ? '' : shareLabel() }}</span>
      </header>

      <!-- Password page for locked galleries — no account needed -->
      <section class="gate" *ngIf="g.locked" aria-labelledby="gate-title">
        <div class="gate-card">
          <span class="gate-icon" aria-hidden="true">🔒</span>
          <h2 id="gate-title">This gallery is password protected.</h2>
          <p class="muted">
            Enter the password you were given to see the photos. No account needed.
          </p>
          <form (ngSubmit)="submitUnlock()" class="gate-form">
            <label class="sr-only" for="gallery-pw">Gallery password</label>
            <input
              id="gallery-pw"
              type="password"
              [(ngModel)]="password"
              name="password"
              placeholder="Password"
              [disabled]="unlocking()"
              autocomplete="current-password"
              (input)="unlockError.set('')"
              required
            />
            <button
              class="btn-accent"
              type="submit"
              [disabled]="!password || unlocking() || captcha === null"
            >
              {{ unlocking() ? 'Checking…' : 'Unlock' }}
            </button>
          </form>
          <app-turnstile class="gate-captcha" (token)="captcha = $event"></app-turnstile>
          <p class="gate-err" *ngIf="unlockError()" role="alert">{{ unlockError() }}</p>
          <p class="gate-foot">You'll stay unlocked on this device.</p>
        </div>
      </section>

      <ng-container *ngIf="!g.locked" [ngSwitch]="g.layout">
        <!-- MASONRY -->
        <section *ngSwitchCase="'masonry'" class="masonry">
          <figure class="cell" appReveal *ngFor="let p of g.photos; let i = index" (click)="open(i)">
            <app-photo
              [src]="api.imageUrl(p.thumbnail_url)"
              [alt]="p.title || p.filename"
              fit="natural"
              [width]="p.width"
              [height]="p.height"
            ></app-photo>
            <app-photo-stats *ngIf="g.social" [photo]="p"></app-photo-stats>
          </figure>
        </section>

        <!-- UNIFORM GRID -->
        <section *ngSwitchCase="'grid'" class="uniform">
          <figure class="cell" appReveal *ngFor="let p of g.photos; let i = index" (click)="open(i)">
            <app-photo
              [src]="api.imageUrl(p.thumbnail_url)"
              [alt]="p.title || p.filename"
              fit="cover"
            ></app-photo>
            <app-photo-stats *ngIf="g.social" [photo]="p"></app-photo-stats>
          </figure>
        </section>

        <!-- EDITORIAL -->
        <section *ngSwitchCase="'editorial'" class="editorial">
          <figure class="cell" appReveal *ngFor="let p of g.photos; let i = index" (click)="open(i)">
            <app-photo
              [src]="api.imageUrl(p.thumbnail_url)"
              [alt]="p.title || p.filename"
              fit="natural"
              [width]="p.width"
              [height]="p.height"
            ></app-photo>
            <figcaption *ngIf="p.title || p.caption">
              <strong *ngIf="p.title">{{ p.title }}</strong>
              <span *ngIf="p.caption">{{ p.caption }}</span>
            </figcaption>
            <app-photo-stats *ngIf="g.social" [photo]="p"></app-photo-stats>
          </figure>
        </section>

        <!-- SLIDESHOW -->
        <section *ngSwitchCase="'slideshow'" class="slideshow">
          <button class="snav prev" (click)="slidePrev(g.photos.length)" aria-label="Previous">‹</button>
          <figure class="slide" (click)="open(slide())">
            <img
              [src]="api.imageUrl(g.photos[slide()].thumbnail_url)"
              [alt]="g.photos[slide()].title || g.photos[slide()].filename"
            />
          </figure>
          <button class="snav next" (click)="slideNext(g.photos.length)" aria-label="Next">›</button>
          <div class="dots">
            <span *ngFor="let p of g.photos; let i = index" [class.on]="i === slide()"></span>
          </div>
        </section>

        <!-- MOOD BOARD -->
        <section *ngSwitchCase="'moodboard'" class="moodboard">
          <figure
            class="cell"
            appReveal
            *ngFor="let p of g.photos; let i = index"
            [style.--rot.deg]="rotation(p)"
            (click)="open(i)"
          >
            <img [src]="api.imageUrl(p.thumbnail_url)" [alt]="p.title || p.filename" loading="lazy" />
            <app-photo-stats *ngIf="g.social" [photo]="p"></app-photo-stats>
          </figure>
        </section>

        <!-- COLLAGE / OVERLAP -->
        <section *ngSwitchCase="'collage'" class="collage">
          <figure
            class="cell"
            appReveal
            *ngFor="let p of g.photos; let i = index"
            [style.width.px]="collageWidth(p)"
            [style.--rot.deg]="collageRotate(p)"
            [style.zIndex]="collageZ(p)"
            (click)="open(i)"
          >
            <img [src]="api.imageUrl(p.thumbnail_url)" [alt]="p.title || p.filename" loading="lazy" />
            <app-photo-stats *ngIf="g.social" [photo]="p"></app-photo-stats>
          </figure>
        </section>

        <!-- POLAROID WALL -->
        <section *ngSwitchCase="'polaroid'" class="polaroid">
          <figure class="cell" appReveal *ngFor="let p of g.photos; let i = index" (click)="open(i)">
            <div class="frame" [style.--rot.deg]="collageRotate(p)">
              <img [src]="api.imageUrl(p.thumbnail_url)" [alt]="p.title || p.filename" loading="lazy" />
              <span class="cap">{{ p.title || p.caption || ' ' }}</span>
            </div>
            <app-photo-stats *ngIf="g.social" [photo]="p"></app-photo-stats>
          </figure>
        </section>

        <!-- FILMSTRIP -->
        <section *ngSwitchCase="'filmstrip'" class="filmstrip">
          <div class="reel">
            <figure class="frame" *ngFor="let p of g.photos; let i = index" (click)="open(i)">
              <img [src]="api.imageUrl(p.thumbnail_url)" [alt]="p.title || p.filename" loading="lazy" />
            </figure>
          </div>
        </section>

        <!-- MARQUEE DRIFT -->
        <section *ngSwitchCase="'marquee'" class="marquee">
          <div class="row" *ngFor="let row of marqueeRows(g.photos); let r = index" [class.reverse]="r % 2 === 1">
            <div class="track" [style.animationDuration.s]="38 + r * 12">
              <figure *ngFor="let p of dup(row)" (click)="openPhoto(p)">
                <img [src]="api.imageUrl(p.thumbnail_url)" [alt]="p.title || p.filename" loading="lazy" />
              </figure>
            </div>
          </div>
        </section>
      </ng-container>

      <section class="talk" id="comments" *ngIf="g.social">
        <h2>Comments <span class="mono">{{ g.comment_count || 0 }}</span></h2>
        <app-comments
          [galleryId]="g.id"
          [photoId]="null"
          placeholder="Leave a note on the whole gallery…"
          (countChange)="g.comment_count = $event"
        ></app-comments>
      </section>
      <p class="talk-note" *ngIf="!g.social && !g.locked">
        Comments and capys are for people this gallery is shared with.
      </p>
    </div>

    <p class="hint" *ngIf="loading()">loading…</p>
    <div class="hint" *ngIf="notFound()">
      <p>Gallery not found.</p>
      <p *ngIf="!auth.isLoggedIn()" class="hint-sub">
        If it was shared with your account,
        <a [routerLink]="['/login']" [queryParams]="{ next: '/galleries/' + slug }">log in</a>
        to see it.
      </p>
    </div>

    <app-lightbox
      *ngIf="lightboxIndex() !== null && gallery()"
      [photos]="gallery()!.photos"
      [index]="lightboxIndex()!"
      [social]="socialCtx()"
      [startWithComments]="startWithComments"
      (close)="closeLightbox()"
    ></app-lightbox>
  `,
  styles: [
    `
      .wrap {
        max-width: var(--max-width);
        margin: 0 auto;
        padding: clamp(1.5rem, 5vw, 4rem);
      }
      .head {
        text-align: center;
        margin-bottom: 2.5rem;
      }
      .head h1 {
        font-size: clamp(2rem, 6vw, 3.4rem);
      }
      .accent-rule {
        width: 64px;
        height: 4px;
        margin: 0.7rem auto 0;
        border-radius: 2px;
        background: var(--color-accent);
      }
      .head p {
        color: var(--color-muted);
        max-width: 60ch;
        margin: 0.8rem auto 0;
      }
      .talk {
        max-width: 640px;
        margin: clamp(2rem, 5vw, 3.5rem) auto 0;
        padding-top: 1.5rem;
        border-top: 1px solid var(--color-border);
      }
      .talk h2 {
        display: flex;
        align-items: baseline;
        gap: 0.6rem;
        font-size: 1.3rem;
        margin: 0 0 1rem;
      }
      .talk h2 .mono {
        font-size: 0.8rem;
        color: var(--color-muted);
      }
      .talk-note {
        text-align: center;
        color: var(--color-muted);
        font-size: 0.85rem;
        margin: 2rem 0 0;
      }
      .head-actions {
        display: flex;
        flex-wrap: wrap;
        justify-content: center;
        gap: 0.6rem;
        margin-top: 1.2rem;
      }
      .action {
        display: inline-flex;
        align-items: center;
        gap: 0.45rem;
        padding: 0.45rem 1rem;
        background: transparent;
        border: 1px solid var(--color-border);
        border-radius: 999px;
        font-family: var(--font-display);
        font-size: 0.9rem;
        color: var(--color-ink);
        transition: border-color 0.2s var(--ease);
      }
      .action:hover {
        border-color: var(--color-accent);
      }
      .action:focus-visible {
        outline: 2px solid var(--color-accent);
        outline-offset: 2px;
      }
      .action .mono {
        font-size: 0.75rem;
        color: var(--color-muted);
      }
      figure {
        margin: 0;
        cursor: pointer;
      }
      img {
        display: block;
        width: 100%;
        border-radius: var(--radius);
      }
      .cell {
        position: relative; /* anchors the capy/comment stats badge */
        opacity: 0;
        transform: translateY(16px);
        transition: opacity 0.6s var(--ease), transform 0.6s var(--ease);
      }
      .cell.revealed {
        opacity: 1;
        transform: translateY(0);
      }

      /* masonry */
      .masonry {
        columns: 4 280px;
        column-gap: var(--gap);
      }
      .masonry .cell {
        margin-bottom: var(--gap);
        break-inside: avoid;
      }

      /* uniform grid — the cell defines the square box that app-photo fills */
      .uniform {
        display: grid;
        grid-template-columns: repeat(auto-fill, minmax(240px, 1fr));
        gap: var(--gap);
      }
      .uniform .cell {
        aspect-ratio: 1;
      }

      /* Decorative layouts keep a plain image element; give them a warm
         placeholder block so slow connections don't show empty space
         before the image paints. */
      .slideshow img,
      .moodboard img,
      .collage img,
      .polaroid img,
      .filmstrip img,
      .marquee img {
        background: var(--color-surface);
      }

      /* editorial */
      .editorial {
        max-width: 900px;
        margin: 0 auto;
        display: flex;
        flex-direction: column;
        gap: clamp(3rem, 8vw, 6rem);
      }
      .editorial figcaption {
        display: flex;
        flex-direction: column;
        gap: 0.2rem;
        margin-top: 0.8rem;
        color: var(--color-muted);
        font-size: 0.9rem;
      }
      .editorial figcaption strong {
        font-family: var(--font-display);
        color: var(--color-ink);
      }

      /* slideshow */
      .slideshow {
        display: grid;
        grid-template-columns: auto 1fr auto;
        align-items: center;
        gap: 1rem;
        position: relative;
      }
      .slide img {
        max-height: 78vh;
        object-fit: contain;
        margin: 0 auto;
      }
      .snav {
        background: transparent;
        border: 1px solid var(--color-border);
        color: var(--color-ink);
        width: 3rem;
        height: 3rem;
        border-radius: 50%;
        font-size: 1.7rem;
      }
      .snav:hover {
        background: var(--color-accent);
        color: #fff;
        border-color: var(--color-accent);
      }
      .dots {
        grid-column: 1 / -1;
        display: flex;
        justify-content: center;
        gap: 0.4rem;
        margin-top: 1rem;
      }
      .dots span {
        width: 7px;
        height: 7px;
        border-radius: 50%;
        background: var(--color-border);
      }
      .dots span.on {
        background: var(--color-accent);
      }

      /* mood board */
      .moodboard {
        display: flex;
        flex-wrap: wrap;
        justify-content: center;
        gap: clamp(0.5rem, 2vw, 1.5rem);
        padding: 2rem 0;
      }
      .moodboard .cell {
        width: clamp(180px, 24vw, 320px);
        transform: rotate(var(--rot)) translateY(16px);
        transition: transform 0.4s var(--ease), opacity 0.6s var(--ease);
      }
      .moodboard .cell.revealed {
        transform: rotate(var(--rot)) translateY(0);
      }
      .moodboard .cell img {
        box-shadow: 0 12px 30px rgba(0, 0, 0, 0.25);
      }
      .moodboard .cell:hover {
        transform: rotate(0deg) scale(1.04);
        z-index: 2;
      }

      /* ── COLLAGE / OVERLAP ── */
      .collage {
        display: flex;
        flex-wrap: wrap;
        justify-content: center;
        align-items: center;
        padding: clamp(2rem, 5vw, 4rem) 0;
      }
      .collage .cell {
        margin: clamp(-2.4rem, -3vw, -1.2rem);
        transform: rotate(var(--rot)) translateY(18px);
        transition: transform 0.3s var(--ease), opacity 0.6s var(--ease);
        border-radius: var(--radius);
        overflow: hidden;
        box-shadow: 0 16px 44px rgba(0, 0, 0, 0.4);
      }
      .collage .cell.revealed {
        transform: rotate(var(--rot)) translateY(0);
      }
      .collage .cell:hover {
        transform: rotate(0deg) scale(1.07);
        z-index: 999 !important;
        box-shadow: 0 24px 60px rgba(0, 0, 0, 0.5);
      }
      .collage .cell img {
        display: block;
        width: 100%;
      }

      /* ── POLAROID WALL ── */
      .polaroid {
        display: flex;
        flex-wrap: wrap;
        justify-content: center;
        align-items: flex-start;
        gap: clamp(0.6rem, 2vw, 1.6rem);
        padding: 2rem 0;
      }
      .polaroid .cell {
        width: clamp(180px, 24vw, 280px);
      }
      .polaroid .frame {
        background: #fdfdfb;
        padding: 12px 12px 0;
        border-radius: 2px;
        box-shadow: 0 12px 30px rgba(0, 0, 0, 0.3);
        transform: rotate(var(--rot));
        transition: transform 0.25s var(--ease);
      }
      .polaroid .frame img {
        display: block;
        width: 100%;
        aspect-ratio: 1;
        object-fit: cover;
        border-radius: 0;
      }
      .polaroid .cap {
        display: block;
        text-align: center;
        color: #2a2a26;
        font-family: 'Caveat', cursive;
        font-size: 1.3rem;
        line-height: 1.2;
        padding: 0.45rem 0.3rem 0.7rem;
        min-height: 1.9rem;
      }
      .polaroid .cell:hover .frame {
        transform: rotate(0deg) scale(1.04);
      }

      /* ── FILMSTRIP ── */
      .filmstrip {
        overflow-x: auto;
        padding: 1rem 0 2rem;
      }
      .reel {
        position: relative;
        display: inline-flex;
        gap: 6px;
        padding: 24px 12px;
        background: #141414;
        border-radius: 4px;
      }
      .reel::before,
      .reel::after {
        content: '';
        position: absolute;
        left: 10px;
        right: 10px;
        height: 9px;
        background: repeating-linear-gradient(
          to right,
          #d9d9d9 0 9px,
          transparent 9px 21px
        );
        border-radius: 2px;
      }
      .reel::before {
        top: 7px;
      }
      .reel::after {
        bottom: 7px;
      }
      .filmstrip .frame {
        flex: 0 0 auto;
        margin: 0;
        width: clamp(220px, 40vw, 360px);
      }
      .filmstrip .frame img {
        display: block;
        width: 100%;
        height: clamp(160px, 30vh, 260px);
        object-fit: cover;
        border: 1px solid #000;
        border-radius: 0;
      }

      /* ── MARQUEE DRIFT ── */
      .marquee {
        display: flex;
        flex-direction: column;
        gap: 12px;
        overflow: hidden;
        padding: 1rem 0;
      }
      .marquee .row {
        overflow: hidden;
      }
      .marquee .track {
        display: flex;
        gap: 12px;
        width: max-content;
        animation-name: marquee-scroll;
        animation-timing-function: linear;
        animation-iteration-count: infinite;
      }
      .marquee .row.reverse .track {
        animation-direction: reverse;
      }
      .marquee .track:hover {
        animation-play-state: paused;
      }
      @keyframes marquee-scroll {
        from {
          transform: translateX(0);
        }
        to {
          transform: translateX(-50%);
        }
      }
      .marquee figure {
        flex: 0 0 auto;
        margin: 0;
        height: clamp(140px, 22vh, 220px);
      }
      .marquee figure img {
        display: block;
        height: 100%;
        width: auto;
        border-radius: var(--radius);
      }

      .hint {
        text-align: center;
        color: var(--color-muted);
        font-family: var(--font-mono);
        padding: 3rem;
      }

      /* ── Password gate ── */
      .gate {
        display: grid;
        place-items: center;
        padding: 2rem 0 4rem;
      }
      .gate-card {
        width: min(420px, 100%);
        text-align: center;
        padding: 2rem 1.6rem;
        background: var(--color-surface);
        border: 1.5px solid var(--color-border);
        border-radius: calc(var(--radius) * 5);
        box-shadow: 0 40px 80px -30px rgba(20, 17, 16, 0.4);
        animation: gate-in 0.35s var(--ease);
      }
      @keyframes gate-in {
        from {
          opacity: 0;
          transform: translateY(8px);
        }
      }
      .gate-icon {
        display: block;
        font-size: 1.8rem;
        margin-bottom: 0.4rem;
      }
      .gate-card h2 {
        font-family: var(--font-display);
        font-weight: 800;
        letter-spacing: -0.03em;
        font-size: 1.3rem;
        margin: 0 0 0.3rem;
      }
      .gate-card .muted {
        color: var(--color-muted);
        margin: 0 0 1.4rem;
        font-size: 0.92rem;
      }
      .gate-form {
        display: flex;
        gap: 0.5rem;
      }
      .gate-form input {
        flex: 1 1 auto;
        font-family: var(--font-body);
        font-size: 1rem;
        padding: 0.65rem 0.85rem;
        background: var(--color-paper);
        border: 1.5px solid var(--color-border);
        border-radius: var(--radius);
        color: var(--color-ink);
      }
      .gate-form input:focus {
        outline: 2px solid var(--color-accent);
        border-color: transparent;
      }
      .gate-err {
        color: var(--color-accent);
        margin: 0.8rem 0 0;
        font-size: 0.88rem;
      }
      .gate-captcha {
        margin-top: 0.8rem;
      }
      .gate-foot {
        margin: 1rem 0 0;
        font-size: 0.78rem;
        color: var(--color-muted);
      }
      .sr-only {
        position: absolute;
        width: 1px;
        height: 1px;
        overflow: hidden;
        clip: rect(0 0 0 0);
        white-space: nowrap;
      }
      .hint-sub {
        font-family: var(--font-body);
        font-size: 0.9rem;
      }
      .hint-sub a {
        color: var(--color-ink);
        text-decoration: underline;
        text-underline-offset: 3px;
      }
    `,
  ],
})
export class GalleryDetailComponent implements OnInit, OnDestroy {
  gallery = signal<GalleryDetail | null>(null);
  loading = signal(true);
  notFound = signal(false);
  lightboxIndex = signal<number | null>(null);
  slide = signal(0);

  // Password gate state
  password = '';
  unlocking = signal(false);
  unlockError = signal('');
  /** Turnstile token: null until solved ('' when no captcha is configured). */
  captcha: string | null = null;
  @ViewChild(TurnstileComponent) turnstile?: TurnstileComponent;
  slug = '';

  constructor(
    private route: ActivatedRoute,
    public api: ApiService,
    public auth: AuthService,
    private theme: ThemeService,
  ) {}

  /** Lightbox social context: capys + comments for members of this gallery. */
  socialCtx = computed(() => {
    const g = this.gallery();
    return g?.social ? { galleryId: g.id } : null;
  });
  startWithComments = false;

  ngOnInit(): void {
    this.slug = this.route.snapshot.paramMap.get('slug')!;
    // Older builds saved the plaintext password here; never keep it around.
    this.removeStored(`captionato_gal_pw:${this.slug}`);
    const token = this.storedToken();
    this.api.getGallery(this.slug, token).subscribe({
      next: (g) => {
        // Still locked with a token → it expired or the password changed.
        if (g.locked && token) this.removeStored(this.tokenKey());
        this.show(g);
        this.loading.set(false);
      },
      error: () => {
        this.loading.set(false);
        this.notFound.set(true);
      },
    });
  }

  private show(g: GalleryDetail): void {
    this.gallery.set(g);
    this.theme.setGalleryOverride(g.force_theme, g.accent_color ?? null);
    this.applyDeepLink(g);
  }

  submitUnlock(): void {
    const pw = this.password;
    if (!pw || this.captcha === null) return;
    this.unlocking.set(true);
    this.unlockError.set('');
    this.api.unlockGallery(this.slug, pw, this.captcha).subscribe({
      next: (res) => {
        if (res.access_token) this.store(this.tokenKey(), res.access_token);
        this.password = '';
        this.unlocking.set(false);
        this.show(res.gallery);
      },
      error: (e) => {
        this.unlocking.set(false);
        this.turnstile?.reset(); // captcha tokens are single-use
        const detail = typeof e.error?.detail === 'string' ? e.error.detail : '';
        this.unlockError.set(
          e.status === 403
            ? 'Wrong password.'
            : (e.status === 429 || e.status === 400) && detail
              ? detail
              : 'Something went wrong. Try again.',
        );
      },
    });
  }

  // ── Visitor token ── A gallery-scoped token from the API, kept per slug so
  // a refresh or return visit doesn't re-prompt. The password is never stored;
  // changing it on the server ends every saved token.
  private tokenKey(): string {
    return `captionato_gal_access:${this.slug}`;
  }
  private storedToken(): string | null {
    try {
      return localStorage.getItem(this.tokenKey());
    } catch {
      return null;
    }
  }
  private store(key: string, value: string): void {
    try {
      localStorage.setItem(key, value);
    } catch {
      /* private mode — they'll re-enter the password next visit */
    }
  }
  private removeStored(key: string): void {
    try {
      localStorage.removeItem(key);
    } catch {
      /* ignore */
    }
  }

  // ── Share ── The clean gallery link (never the visitor's token): the
  // recipient still needs the password or an account. Uses the phone's share
  // sheet where there is one, otherwise copies the link.
  shareLabel = signal('Share');
  private shareTimer: ReturnType<typeof setTimeout> | null = null;

  async share(g: GalleryDetail): Promise<void> {
    const url = `${window.location.origin}/galleries/${g.slug}`;
    if (typeof navigator.share === 'function') {
      try {
        await navigator.share({ title: g.name, text: g.description || g.name, url });
        return;
      } catch (e) {
        if ((e as DOMException)?.name === 'AbortError') return; // user closed the sheet
      }
    }
    if (await copyText(url)) {
      this.flashShare('Link copied');
    } else {
      // Clipboard blocked (some in-app browsers): let them copy it by hand.
      window.prompt('Copy this link:', url);
    }
  }

  private flashShare(label: string): void {
    this.shareLabel.set(label);
    if (this.shareTimer) clearTimeout(this.shareTimer);
    this.shareTimer = setTimeout(() => this.shareLabel.set('Share'), 2200);
  }

  ngOnDestroy(): void {
    this.theme.clearGalleryOverride();
    if (this.shareTimer) clearTimeout(this.shareTimer);
  }

  open(index: number): void {
    this.lightboxIndex.set(index);
  }

  slideNext(len: number): void {
    this.slide.set((this.slide() + 1) % len);
  }
  slidePrev(len: number): void {
    this.slide.set((this.slide() - 1 + len) % len);
  }

  /** Stable hash seeded by photo id, so seeded layouts don't reshuffle on
   *  re-render. */
  private hash(id: string): number {
    let h = 0;
    for (const ch of id) h = (h * 31 + ch.charCodeAt(0)) & 0xffff;
    return h;
  }

  /** Stable small rotation seeded by photo id (mood board + collage + polaroid). */
  rotation(p: Photo): number {
    return ((this.hash(p.id) % 11) - 5) * 0.8; // -4°..+4°
  }
  collageRotate(p: Photo): number {
    return ((this.hash(p.id + 'r') % 13) - 6) * 0.9; // -5.4°..+5.4°
  }
  /** Seeded width tier so the collage has wildly varied sizes. */
  collageWidth(p: Photo): number {
    return 170 + (this.hash(p.id + 'w') % 5) * 48; // 170..362px
  }
  /** Seeded stacking order so some photos sit in front of others. */
  collageZ(p: Photo): number {
    return 1 + (this.hash(p.id + 'z') % 20);
  }

  /** Split photos into three rows for the marquee, spread evenly. */
  marqueeRows(photos: Photo[]): Photo[][] {
    const rows: Photo[][] = [[], [], []];
    photos.forEach((p, i) => rows[i % 3].push(p));
    return rows.filter((r) => r.length > 0);
  }
  /** ?photo=<id>[&comments=1] opens that photo (and its comments);
   *  #comments scrolls to the gallery thread — used by admin feed links. */
  private applyDeepLink(g: GalleryDetail): void {
    const q = this.route.snapshot.queryParamMap;
    const photoId = q.get('photo');
    if (photoId) {
      const idx = g.photos.findIndex((p) => p.id === photoId);
      if (idx >= 0) {
        this.startWithComments = q.get('comments') === '1';
        this.lightboxIndex.set(idx);
      }
    } else if (this.route.snapshot.fragment === 'comments') {
      setTimeout(() => document.getElementById('comments')?.scrollIntoView({ behavior: 'smooth' }), 300);
    }
  }

  closeLightbox(): void {
    this.startWithComments = false;
    this.lightboxIndex.set(null);
  }

  /** Duplicate a row so the marquee animation loops seamlessly. */
  dup(row: Photo[]): Photo[] {
    return [...row, ...row];
  }
  /** Open the lightbox at a photo's position in the full gallery. */
  openPhoto(p: Photo): void {
    const idx = this.gallery()?.photos.findIndex((x) => x.id === p.id) ?? -1;
    if (idx >= 0) this.lightboxIndex.set(idx);
  }
}

/** Copy to the clipboard: the async Clipboard API, falling back to the legacy
 *  execCommand path where that's blocked. Resolves false if both fail. */
async function copyText(text: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    const ta = document.createElement('textarea');
    ta.value = text;
    ta.setAttribute('readonly', '');
    ta.style.position = 'fixed';
    ta.style.opacity = '0';
    document.body.appendChild(ta);
    ta.select();
    try {
      return document.execCommand('copy');
    } catch {
      return false;
    } finally {
      ta.remove();
    }
  }
}
