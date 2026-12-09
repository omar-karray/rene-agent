import { redirect } from "next/navigation";

/** The system's state now lives in Réglages, as its last section. */
export default function EtatPage() {
  redirect("/reglages#etat");
}
