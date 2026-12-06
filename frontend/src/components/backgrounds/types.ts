export interface BackgroundItem {
  id: number;
  title: string;
  duration_seconds: number | null;
  thumbnail_path: string | null;
  is_image: boolean;
}
