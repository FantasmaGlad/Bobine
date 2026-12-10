import threading
import time

import pytest

from app.utils import executors
from app.utils.executors import MediaExecutor, MediaPriority, MediaWorkRunning, light_lanes

WAIT = 10


def _blocked(executor: MediaExecutor) -> threading.Event:
    gate, started = threading.Event(), threading.Event()

    def hold() -> None:
        started.set()
        gate.wait(WAIT)

    executor.submit(MediaPriority.IMPORT, hold)
    assert started.wait(WAIT)
    return gate


def test_les_imports_passent_avant_les_versions_web_et_le_fond():
    executor = MediaExecutor(1)
    gate = _blocked(executor)
    order = []
    futures = [executor.submit(priority, order.append, priority.name)
               for priority in (MediaPriority.BACKGROUND, MediaPriority.RENDITION, MediaPriority.BACKGROUND, MediaPriority.IMPORT)]
    gate.set()
    for future in futures:
        future.result(WAIT)
    assert order == ["IMPORT", "RENDITION", "BACKGROUND", "BACKGROUND"]


def test_les_voies_travaillent_en_parallele():
    executor = MediaExecutor(3)
    barrier = threading.Barrier(3, timeout=WAIT)
    futures = [executor.submit(MediaPriority.IMPORT, barrier.wait) for _ in range(3)]
    assert sorted(future.result(WAIT) for future in futures) == [0, 1, 2]


def test_une_seule_tache_de_fond_a_la_fois():
    executor = MediaExecutor(3)
    lock, active, peak = threading.Lock(), [0], [0]

    def background() -> None:
        with lock:
            active[0] += 1
            peak[0] = max(peak[0], active[0])
        time.sleep(0.1)
        with lock:
            active[0] -= 1

    futures = [executor.submit(MediaPriority.BACKGROUND, background) for _ in range(4)]
    for future in futures:
        future.result(WAIT)
    assert peak[0] == 1


def test_un_import_tourne_a_cote_d_une_tache_de_fond():
    executor = MediaExecutor(3)
    barrier = threading.Barrier(2, timeout=WAIT)
    background = executor.submit(MediaPriority.BACKGROUND, barrier.wait)
    imported = executor.submit(MediaPriority.IMPORT, barrier.wait)
    assert sorted([background.result(WAIT), imported.result(WAIT)]) == [0, 1]


def test_une_tache_en_attente_s_annule_et_une_erreur_remonte():
    executor = MediaExecutor(1)
    gate = _blocked(executor)
    ran = []
    cancelled = executor.submit(MediaPriority.IMPORT, ran.append, "annulée")
    failing = executor.submit(MediaPriority.IMPORT, int, "pas un nombre")
    assert cancelled.cancel()
    gate.set()
    with pytest.raises(ValueError):
        failing.result(WAIT)
    assert ran == [] and cancelled.cancelled()


def test_un_seul_encodage_a_la_fois(monkeypatch):
    from app.media.rendition import progress

    spans = []

    def encode(*args, **kwargs):
        start = time.monotonic()
        time.sleep(0.3)
        spans.append((start, time.monotonic()))
        return 0, ""

    monkeypatch.setattr(progress, "_encode", encode)
    workers = [threading.Thread(target=progress.run_ffmpeg_with_progress, args=(["ffmpeg"], None, None)) for _ in range(2)]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join(WAIT)
    (first_start, first_end), (second_start, _) = sorted(spans)
    assert len(spans) == 2 and second_start >= first_end


@pytest.mark.parametrize("cores,lanes", [(1, 1), (2, 1), (4, 2), (8, 4), (16, 4), (64, 4)])
def test_voies_legeres_moitie_des_coeurs_de_un_a_quatre(cores, lanes):
    assert light_lanes(cores) == lanes


def test_le_pool_des_medias_compte_une_voie_lourde_et_les_voies_legeres():
    assert executors.media_executor.max_workers == 1 + light_lanes()
    assert executors.media_executor.state()["heavy_lanes"] == 1


def test_les_storyboards_sont_une_tache_de_fond_par_video_sans_doublon(monkeypatch):
    from app.videos import storyboard

    submitted = []

    class Recorder:
        def submit(self, priority, fn, *args):
            submitted.append((priority, fn.__name__, args[:1]))

    monkeypatch.setattr(storyboard, "media_executor", Recorder())
    monkeypatch.setattr(storyboard, "_missing", lambda: [(1, "/a.mp4", 60.0), (2, "/b.mp4", 90.0)])
    monkeypatch.setattr(storyboard, "_queued", set())
    storyboard._scan()
    storyboard._scan()
    assert submitted == [(MediaPriority.BACKGROUND, "_generate", (1,)), (MediaPriority.BACKGROUND, "_generate", (2,))]


def test_le_pool_refuse_la_suspension_tant_qu_une_tache_tourne():
    executor = MediaExecutor(2)
    gate = _blocked(executor)
    with pytest.raises(MediaWorkRunning):
        with executor.suspended():
            pass
    gate.set()


def test_une_tache_soumise_pendant_la_suspension_demarre_a_la_sortie():
    executor = MediaExecutor(2)
    started = threading.Event()
    with executor.suspended():
        future = executor.submit(MediaPriority.IMPORT, started.set)
        assert not started.wait(0.2)
    future.result(WAIT)
    assert started.is_set()


def test_une_suspension_en_cours_refuse_la_suivante():
    executor = MediaExecutor(1)
    with executor.suspended():
        with pytest.raises(MediaWorkRunning):
            with executor.suspended():
                pass


def test_le_pool_se_suspend_des_qu_un_resultat_est_rendu():
    executor = MediaExecutor(2)
    for _ in range(200):
        executor.submit(MediaPriority.BACKGROUND, int).result(WAIT)
        with executor.suspended():
            pass
