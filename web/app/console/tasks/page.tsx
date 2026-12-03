import type { Metadata } from "next";
import { TaskBoard } from "./task-board";

export const metadata: Metadata = { title: "Tasks · Console" };

export default function TasksPage() {
  return <TaskBoard />;
}
