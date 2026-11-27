import { HttpClient } from '@angular/common/http';
import { Inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';

import { APP_CONFIG, AppConfig } from '../config';
import {
  AdminUser,
  CapyState,
  Collage,
  CollageFormat,
  CollageLayer,
  CollageLayerInput,
  CommentContext,
  CommentFeed,
  CommentItem,
  Gallery,
  GalleryDetail,
  GalleryInput,
  GalleryUnlockResult,
  Me,
  OneOffUpload,
  Photo,
  PhotoPage,
  Post,
  PostDetail,
  SlideFormat,
  UserRole,
} from '../models';

/** Thin typed wrapper over the Captionato Photos API. The base URL comes from
 *  runtime config; the JWT is attached by the HTTP interceptor. */
@Injectable({ providedIn: 'root' })
export class ApiService {
  readonly base: string;

  constructor(private http: HttpClient, @Inject(APP_CONFIG) cfg: AppConfig) {
    this.base = cfg.apiBaseUrl.replace(/\/$/, '');
  }

  /** Turn an API-relative image path (e.g. /photos/x/thumb) into an absolute URL. */
  imageUrl(path: string): string {
    return path.startsWith('http') ? path : `${this.base}${path}`;
  }

  // ── Auth ──
  login(
    username: string,
    password: string,
    turnstile_token: string | null,
  ): Observable<{ access_token: string }> {
    return this.http.post<{ access_token: string }>(`${this.base}/auth/login`, {
      username,
      password,
      turnstile_token,
    });
  }
  register(body: {
    username: string;
    password: string;
    note: string;
    turnstile_token: string | null;
  }): Observable<{ access_token: string }> {
    return this.http.post<{ access_token: string }>(`${this.base}/auth/register`, body);
  }
  me(): Observable<Me> {
    return this.http.get<Me>(`${this.base}/auth/me`);
  }
  changePassword(current_password: string, new_password: string) {
    return this.http.post(`${this.base}/auth/password`, {
      current_password,
      new_password,
    });
  }

  // ── Users (admin) ──
  getUsers(): Observable<AdminUser[]> {
    return this.http.get<AdminUser[]>(`${this.base}/users`);
  }
  updateUser(
    id: string,
    body: { role?: UserRole; can_download?: boolean; gallery_ids?: string[] },
  ): Observable<AdminUser> {
    return this.http.patch<AdminUser>(`${this.base}/users/${id}`, body);
  }
  resetUserPassword(id: string, new_password: string) {
    return this.http.post(`${this.base}/users/${id}/password`, { new_password });
  }
  deleteUser(id: string) {
    return this.http.delete(`${this.base}/users/${id}`);
  }

  // ── Comments + capys ──
  getComments(ctx: CommentContext): Observable<CommentItem[]> {
    return this.http.get<CommentItem[]>(`${this.base}/comments?${contextQuery(ctx)}`);
  }
  postComment(ctx: CommentContext, body: string, parent_id?: string): Observable<CommentItem> {
    return this.http.post<CommentItem>(`${this.base}/comments`, {
      ...ctx,
      parent_id: parent_id ?? null,
      body,
    });
  }
  editComment(id: string, body: string): Observable<CommentItem> {
    return this.http.patch<CommentItem>(`${this.base}/comments/${id}`, { body });
  }
  deleteComment(id: string) {
    return this.http.delete(`${this.base}/comments/${id}`);
  }
  getCommentFeed(): Observable<CommentFeed> {
    return this.http.get<CommentFeed>(`${this.base}/comments/admin/feed`);
  }
  markCommentsRead() {
    return this.http.post(`${this.base}/comments/admin/read`, {});
  }
  /** `galleryId` is where the viewer sees the photo (null = portfolio). */
  giveCapy(photoId: string, galleryId: string | null): Observable<CapyState> {
    const q = galleryId ? `?gallery_id=${galleryId}` : '';
    return this.http.put<CapyState>(`${this.base}/photos/${photoId}/capy${q}`, {});
  }
  takeCapyBack(photoId: string): Observable<CapyState> {
    return this.http.delete<CapyState>(`${this.base}/photos/${photoId}/capy`);
  }

  // ── Photos ──
  getPhotos(
    page = 1,
    pageSize = 60,
    sort: 'taken' | 'uploaded' = 'taken',
  ): Observable<PhotoPage> {
    return this.http.get<PhotoPage>(
      `${this.base}/photos?page=${page}&page_size=${pageSize}&sort=${sort}`,
    );
  }
  /** Homepage hero feed (public, single page): recent visible photos tagged
   *  'featured' (falls back to recent-overall when nothing is featured yet). */
  getFeaturedPhotos(pageSize = 30): Observable<PhotoPage> {
    return this.http.get<PhotoPage>(
      `${this.base}/photos/featured?page_size=${pageSize}`,
    );
  }
  getExif(photoId: string) {
    return this.http.get(`${this.base}/photos/${photoId}/exif`);
  }

  // ── Photos (admin) ──
  getAdminPhotos(
    page = 1,
    pageSize = 60,
    sort: 'taken' | 'uploaded' = 'taken',
    tag?: string,
  ): Observable<PhotoPage> {
    const tagParam = tag ? `&tag=${encodeURIComponent(tag)}` : '';
    return this.http.get<PhotoPage>(
      `${this.base}/photos/admin?page=${page}&page_size=${pageSize}&sort=${sort}${tagParam}`,
    );
  }
  /** Distinct tag vocabulary across the whole library (admin). */
  getPhotoTags(): Observable<string[]> {
    return this.http.get<string[]>(`${this.base}/photos/tags`);
  }
  uploadPhotos(files: File[]): Observable<Photo[]> {
    const form = new FormData();
    files.forEach((f) => form.append('files', f));
    return this.http.post<Photo[]>(`${this.base}/photos`, form);
  }
  updatePhoto(
    id: string,
    body: {
      title?: string | null;
      caption?: string | null;
      visible?: boolean;
      tags?: string[];
      gallery_ids?: string[];
    },
  ): Observable<Photo> {
    return this.http.patch<Photo>(`${this.base}/photos/${id}`, body);
  }
  deletePhoto(id: string) {
    return this.http.delete(`${this.base}/photos/${id}`);
  }

  // ── Bulk photo actions ──
  bulkSetVisibility(photo_ids: string[], visible: boolean) {
    return this.http.post(`${this.base}/photos/bulk/visibility`, {
      photo_ids,
      visible,
    });
  }
  bulkDelete(photo_ids: string[]) {
    return this.http.post(`${this.base}/photos/bulk/delete`, { photo_ids });
  }
  bulkAddToGalleries(photo_ids: string[], gallery_ids: string[]) {
    return this.http.post(`${this.base}/photos/bulk/galleries`, {
      photo_ids,
      gallery_ids,
    });
  }
  /** Add and/or remove tags across many photos at once. */
  bulkTags(photo_ids: string[], add: string[] = [], remove: string[] = []) {
    return this.http.post(`${this.base}/photos/bulk/tags`, {
      photo_ids,
      add,
      remove,
    });
  }

  // ── Galleries ──
  /** The caller's galleries — all for admin, granted ones for everyone else. */
  getGalleries(): Observable<Gallery[]> {
    return this.http.get<Gallery[]>(`${this.base}/galleries`);
  }
  /** Admin list — all galleries regardless of visibility. */
  getAdminGalleries(): Observable<Gallery[]> {
    return this.http.get<Gallery[]>(`${this.base}/galleries/admin`);
  }
  /** `accessToken` is a password visitor's token from unlockGallery(). */
  getGallery(slug: string, accessToken?: string | null): Observable<GalleryDetail> {
    const headers = accessToken ? { 'X-Gallery-Access': accessToken } : undefined;
    return this.http.get<GalleryDetail>(`${this.base}/galleries/${slug}`, { headers });
  }
  /** Admin detail by id — always full, regardless of visibility/password. */
  getAdminGallery(id: string): Observable<GalleryDetail> {
    return this.http.get<GalleryDetail>(`${this.base}/galleries/admin/${id}`);
  }
  /** Remove one photo from a gallery; the photo stays in the library. */
  removePhotoFromGallery(galleryId: string, photoId: string) {
    return this.http.delete(
      `${this.base}/galleries/${galleryId}/photos/${photoId}`,
    );
  }
  /** Try to unlock a password-gated gallery; 403 on wrong password. */
  /** Open a password gallery. Works without an account; rate-limited and
   *  Turnstile-checked server-side. */
  unlockGallery(
    slug: string,
    password: string,
    turnstile_token: string | null,
  ): Observable<GalleryUnlockResult> {
    return this.http.post<GalleryUnlockResult>(
      `${this.base}/galleries/${slug}/unlock`,
      { password, turnstile_token },
    );
  }
  createGallery(body: GalleryInput): Observable<Gallery> {
    return this.http.post<Gallery>(`${this.base}/galleries`, body);
  }
  updateGallery(id: string, body: Partial<GalleryInput>): Observable<Gallery> {
    return this.http.patch<Gallery>(`${this.base}/galleries/${id}`, body);
  }
  deleteGallery(id: string) {
    return this.http.delete(`${this.base}/galleries/${id}`);
  }
  reorderGalleries(ids: string[]) {
    return this.http.post(`${this.base}/galleries/reorder`, { ids });
  }
  reorderGalleryPhotos(galleryId: string, ids: string[]) {
    return this.http.post(`${this.base}/galleries/${galleryId}/photos/reorder`, {
      ids,
    });
  }

  // ── Collage maker (admin) ──
  getCollages(): Observable<Collage[]> {
    return this.http.get<Collage[]>(`${this.base}/collages`);
  }
  getCollage(id: string): Observable<Collage> {
    return this.http.get<Collage>(`${this.base}/collages/${id}`);
  }
  createCollage(format: CollageFormat, background_color = '#000000'): Observable<Collage> {
    return this.http.post<Collage>(`${this.base}/collages`, {
      format,
      background_color,
    });
  }
  updateCollage(
    id: string,
    body: { background_color?: string; status?: 'draft' | 'exported' },
  ): Observable<Collage> {
    return this.http.patch<Collage>(`${this.base}/collages/${id}`, body);
  }
  deleteCollage(id: string) {
    return this.http.delete(`${this.base}/collages/${id}`);
  }
  addCollageLayer(
    collageId: string,
    body: CollageLayerInput,
  ): Observable<CollageLayer> {
    return this.http.post<CollageLayer>(
      `${this.base}/collages/${collageId}/layers`,
      body,
    );
  }
  updateCollageLayer(
    collageId: string,
    layerId: string,
    body: CollageLayerInput,
  ): Observable<CollageLayer> {
    return this.http.patch<CollageLayer>(
      `${this.base}/collages/${collageId}/layers/${layerId}`,
      body,
    );
  }
  deleteCollageLayer(collageId: string, layerId: string) {
    return this.http.delete(
      `${this.base}/collages/${collageId}/layers/${layerId}`,
    );
  }
  uploadOneOff(collageId: string, file: File): Observable<OneOffUpload> {
    const form = new FormData();
    form.append('file', file);
    return this.http.post<OneOffUpload>(
      `${this.base}/collages/${collageId}/upload-one-off`,
      form,
    );
  }
  generateAutoCollages(
    format: CollageFormat,
    photo_ids: string[],
  ): Observable<Collage[]> {
    return this.http.post<Collage[]>(`${this.base}/collages/generate-auto`, {
      format,
      photo_ids,
    });
  }
  exportCollage(id: string, format: 'jpg' | 'png' = 'jpg'): Observable<Blob> {
    return this.http.post(
      `${this.base}/collages/${id}/export?format=${format}`,
      null,
      { responseType: 'blob' },
    );
  }

  // ── Posts (multi-slide) ──
  getPosts(): Observable<Post[]> {
    return this.http.get<Post[]>(`${this.base}/posts`);
  }
  getPost(id: string): Observable<PostDetail> {
    return this.http.get<PostDetail>(`${this.base}/posts/${id}`);
  }
  createPost(name: string): Observable<PostDetail> {
    return this.http.post<PostDetail>(`${this.base}/posts`, { name });
  }
  updatePost(
    id: string,
    body: { name?: string; status?: 'draft' | 'exported' },
  ): Observable<PostDetail> {
    return this.http.patch<PostDetail>(`${this.base}/posts/${id}`, body);
  }
  deletePost(id: string) {
    return this.http.delete(`${this.base}/posts/${id}`);
  }
  addSlide(postId: string, format: SlideFormat): Observable<PostDetail> {
    return this.http.post<PostDetail>(`${this.base}/posts/${postId}/slides`, {
      format,
    });
  }
  reorderSlides(postId: string, ids: string[]): Observable<void> {
    return this.http.post<void>(`${this.base}/posts/${postId}/slides/reorder`, {
      ids,
    });
  }
  deleteSlide(postId: string, slideId: string) {
    return this.http.delete(`${this.base}/posts/${postId}/slides/${slideId}`);
  }
  exportPost(id: string, format: 'jpg' | 'png' = 'jpg'): Observable<Blob> {
    return this.http.post(
      `${this.base}/posts/${id}/export?format=${format}`,
      null,
      { responseType: 'blob' },
    );
  }
}

function contextQuery(ctx: CommentContext): string {
  const parts: string[] = [];
  if (ctx.gallery_id) parts.push(`gallery_id=${ctx.gallery_id}`);
  if (ctx.photo_id) parts.push(`photo_id=${ctx.photo_id}`);
  return parts.join('&');
}
