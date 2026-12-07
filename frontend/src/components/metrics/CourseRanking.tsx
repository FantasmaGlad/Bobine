"use client";

import React, { useState } from "react";
import Icon from "@/components/Icon";
import { useAppSettings } from "@/lib/settings/AppSettingsContext";
import CourseRow from "./CourseRow";
import type { CourseStat } from "./types";

const RANKING_PAGE = 50;

export default function CourseRanking({ courses }: { courses: CourseStat[] }) {
  const { t } = useAppSettings();
  const [shown, setShown] = useState(RANKING_PAGE);
  const remaining = courses.length - shown;
  return (
    <section className="metrics-section-card">
      <div className="metrics-section-header">
        <div>
          <h3>
            <Icon name="leaderboard" size={20} /> {t("metricsPage.rankingTitle")}
          </h3>
          <p className="metrics-section-subtitle">{t("metricsPage.rankingSubtitle")}</p>
        </div>
      </div>
      {courses.length > 0 ? (
        <>
          <div className="metrics-table-wrapper">
            <table className="metrics-table">
              <thead>
                <tr>
                  <th style={{ width: "48px" }}>{t("metricsPage.thRank")}</th>
                  <th>{t("metricsPage.thCourse")}</th>
                  <th style={{ textAlign: "center" }}>{t("metricsPage.thSessions")}</th>
                  <th style={{ textAlign: "center" }}>{t("metricsPage.thCompletion")}</th>
                  <th style={{ textAlign: "right" }}>{t("metricsPage.thRating")}</th>
                </tr>
              </thead>
              <tbody>
                {courses.slice(0, shown).map((course, idx) => <CourseRow key={course.video_id} course={course} rank={idx + 1} />)}
              </tbody>
            </table>
          </div>
          {remaining > 0 && (
            <button type="button" className="btn btn-secondary metrics-ranking-more" onClick={() => setShown(shown + RANKING_PAGE)}>
              {t("metricsPage.rankingMore", { count: Math.min(RANKING_PAGE, remaining), total: courses.length })}
            </button>
          )}
        </>
      ) : (
        <div className="metrics-empty">
          <p>{t("metricsPage.emptyCourses")}</p>
        </div>
      )}
    </section>
  );
}
