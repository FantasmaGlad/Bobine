import { videoStreamUrl } from "@/lib/player/clientCodecSupport";
import { getApiUrl } from "@/lib/api/apiUrl";
import { unloadMedia } from "@/lib/player/mediaElement";
import type { PlaybackAudioTrack, PlaybackEvent, PlaybackState } from "@/lib/playback/usePlaybackSocket";
import { kioskFeedback, type OsdContent, type SeekHud } from "@/lib/player/kioskFeedback";

export interface KioskMedia {
  video: HTMLVideoElement | null;
  bgVideo: HTMLVideoElement | null;
  audio: HTMLAudioElement | null;
}

export interface KioskEventContext {
  isPrimary: () => boolean;
  lastSeekTime: () => number;
  tryPlay: (el: HTMLMediaElement | null | undefined) => void;
  showOsd: (content: OsdContent) => void;
  showVolumeHud: (state: { level: number; muted: boolean }) => void;
  showSeekHud: (hud: SeekHud) => void;
}

type Handler = (s: KioskSync, ctx: KioskEventContext) => void;

interface KioskSync extends KioskMedia {
  data: PlaybackState;
  track: PlaybackAudioTrack | null;
  backgroundId: number | null;
  backgroundIsImage: boolean;
}

function syncState(data: PlaybackState, media: KioskMedia): KioskSync {
  const index = data.audio_track_index;
  return {
    ...media,
    data,
    track: data.audio_tracks && index !== null && index !== undefined ? data.audio_tracks[index] : null,
    backgroundId: data.current_background?.id ?? data.current_audio_course?.background_id ?? null,
    backgroundIsImage: data.current_background?.is_image ?? false,
  };
}

function applyVolume(el: HTMLMediaElement, volume: number): void {
  el.muted = false;
  el.volume = volume / 100;
}

function lacksSource(el: HTMLMediaElement, src: string): boolean {
  return !el.src || !el.src.endsWith(src);
}

const backgroundUrl = (id: number) => getApiUrl(`/backgrounds/${id}/stream`);
const trackUrl = (id: number) => getApiUrl(`/audio/tracks/${id}/stream`);

function syncAudioToTrack({ audio, track, data }: KioskSync): void {
  if (!audio || !track) return;
  const src = trackUrl(track.id);
  if (lacksSource(audio, src)) {
    audio.src = src;
    audio.load();
  }
  applyVolume(audio, data.volume);
  if (!data.audio_playing) audio.pause();
}

function syncBackgroundLayer({ bgVideo, backgroundId, backgroundIsImage, data }: KioskSync): void {
  if (!bgVideo) return;
  if (!backgroundId || backgroundIsImage) {
    unloadMedia(bgVideo);
    return;
  }
  const src = backgroundUrl(backgroundId);
  if (lacksSource(bgVideo, src)) {
    bgVideo.src = src;
    bgVideo.load();
    if (data.audio_playing) bgVideo.play().catch(() => {});
  }
}

function syncEverything(s: KioskSync): void {
  const { data, video, bgVideo, audio, track, backgroundId, backgroundIsImage } = s;
  if (!data.current_video) unloadMedia(video);
  if (!backgroundId || backgroundIsImage) unloadMedia(bgVideo);
  if (!data.current_audio_course) unloadMedia(audio);
  if (backgroundId && !backgroundIsImage && bgVideo) {
    const src = backgroundUrl(backgroundId);
    if (lacksSource(bgVideo, src)) bgVideo.src = src;
    if (!data.current_audio_course || data.audio_playing) bgVideo.play().catch(() => {});
    else bgVideo.pause();
  }
  if (data.current_audio_course && audio && track) {
    const src = trackUrl(track.id);
    if (lacksSource(audio, src)) {
      audio.src = src;
      audio.load();
    }
    applyVolume(audio, data.volume);
  }
  if (!video || !data.current_video) return;
  const src = videoStreamUrl(getApiUrl, data.current_video.id);
  applyVolume(video, data.volume);
  if (lacksSource(video, src)) {
    video.src = src;
    video.load();
  }
}

function followTick({ data, audio, bgVideo, track }: KioskSync, ctx: KioskEventContext): void {
  if (ctx.isPrimary()) return;
  if (Date.now() - ctx.lastSeekTime() < 3000) return;
  if (!data.current_audio_course || !audio || !track || !bgVideo || !bgVideo.src) return;
  if (data.audio_playing && bgVideo.paused) ctx.tryPlay(bgVideo);
  else if (!data.audio_playing && !bgVideo.paused) bgVideo.pause();
}

function loadVideo({ data, video, bgVideo, audio }: KioskSync): void {
  unloadMedia(bgVideo);
  unloadMedia(audio);
  if (!video || !data.current_video) return;
  video.src = videoStreamUrl(getApiUrl, data.current_video.id);
  applyVolume(video, data.volume);
  video.load();
}

function loadBackground({ data, video, bgVideo, audio, backgroundIsImage }: KioskSync): void {
  unloadMedia(video);
  unloadMedia(audio);
  if (backgroundIsImage) {
    unloadMedia(bgVideo);
    return;
  }
  if (!bgVideo || !data.current_background) return;
  bgVideo.src = backgroundUrl(data.current_background.id);
  bgVideo.load();
  bgVideo.play().catch(() => {});
}

function play({ data, audio, bgVideo }: KioskSync, ctx: KioskEventContext): void {
  if (!data.current_audio_course) return;
  ctx.tryPlay(audio);
  if (bgVideo && bgVideo.src) ctx.tryPlay(bgVideo);
}

function pause({ data, video, audio, bgVideo }: KioskSync): void {
  if (data.current_audio_course) {
    audio?.pause();
    bgVideo?.pause();
  } else {
    video?.pause();
  }
}

function stop({ video, bgVideo, audio }: KioskSync): void {
  unloadMedia(video);
  unloadMedia(bgVideo);
  unloadMedia(audio);
}

function volume({ data, video, audio }: KioskSync, ctx: KioskEventContext): void {
  if (video) applyVolume(video, data.volume);
  if (audio) applyVolume(audio, data.volume);
  ctx.showVolumeHud({ level: data.volume / 100, muted: false });
}

const feedback = (cause: string): Handler => ({ data }, ctx) => {
  const shown = kioskFeedback(cause, data);
  if (shown && "seekHud" in shown) ctx.showSeekHud(shown.seekHud);
  else if (shown) ctx.showOsd(shown.osd);
};

function changeTrack(s: KioskSync): void {
  syncBackgroundLayer(s);
  syncAudioToTrack(s);
}

const HANDLERS: Record<string, Handler> = {
  sync: syncEverything,
  position_tick: followTick,
  load: loadVideo,
  load_background: loadBackground,
  load_audio_course: (s) => {
    unloadMedia(s.video);
    changeTrack(s);
  },
  audio_set_background: (s) => {
    unloadMedia(s.video);
    syncBackgroundLayer(s);
  },
  audio_next_track: changeTrack,
  audio_previous_track: changeTrack,
  audio_jump_to_track: changeTrack,
  audio_restart_track: changeTrack,
  play,
  pause,
  stop,
  seek: feedback("seek"),
  speed: feedback("speed"),
  volume,
};

export function applyKioskEvent(evt: PlaybackEvent, media: KioskMedia, ctx: KioskEventContext): void {
  HANDLERS[evt.cause]?.(syncState(evt.data, media), ctx);
}
