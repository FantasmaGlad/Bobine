import type { ApiResult } from "../api/apiError.ts";
import { requestJson } from "../api/apiRequest.ts";
import { getApiUrl } from "../api/apiUrl.ts";

export function getDevicesApiUrl(path: string): string {
  return getApiUrl(`/devices${path}`);
}

export function devicesRequest<T>(path: string, init?: { method?: string; body?: unknown }): Promise<ApiResult<T>> {
  return requestJson<T>(getDevicesApiUrl(path), init);
}
