"use client";

// The charts are local SVG components, so they are small enough to ship
// without a separate dynamic chunk or a loading placeholder.
export { Heatmap, RatingDistribution } from "./charts-lite";
export { ActivityChart, MonthlyChart, RatingChart, TopicBars, DifficultyPie } from "./charts";
