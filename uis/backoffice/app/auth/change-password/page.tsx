"use client";

import { FormEvent, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";

const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "").replace(/\/+$/, "");

export default function ChangePasswordPage() {
  const router = useRouter();

  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [error, setError] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [success, setSuccess] = useState(false);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const token = localStorage.getItem("access_token");
    if (!token) {
      router.replace("/auth/login");
      return;
    }
    setLoading(false);
  }, [router]);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");

    if (newPassword !== confirmPassword) {
      setError("Las contraseñas no coinciden");
      return;
    }

    if (newPassword.length < 8) {
      setError("La contraseña debe tener al menos 8 caracteres");
      return;
    }

    setIsSubmitting(true);

    try {
      const token = localStorage.getItem("access_token");

      const response = await fetch(`${API_URL}/api/auth/change-password`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({
          current_password: currentPassword,
          new_password: newPassword,
        }),
      });

      if (!response.ok) {
        const payload = await response.json().catch(() => ({}));
        if (response.status === 401) {
          localStorage.removeItem("access_token");
          router.replace("/auth/login");
          return;
        }
        throw new Error(
          typeof payload.detail === "string"
            ? payload.detail
            : "No se pudo cambiar la contraseña",
        );
      }

      setSuccess(true);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "No se pudo conectar con el servidor.");
    } finally {
      setIsSubmitting(false);
    }
  }

  if (loading) {
    return (
      <div className="auth-page">
        <div className="auth-card">
          <p className="auth-subtitle" style={{ textAlign: "center" }}>
            Verificando sesión…
          </p>
        </div>
      </div>
    );
  }

  if (success) {
    return (
      <div className="auth-page">
        <div className="auth-card">
          <div className="auth-brand">
            <span className="brand-mark">H</span>
            <span className="brand-label">HealthCore</span>
          </div>
          <h1 className="auth-title">Contraseña actualizada</h1>
          <p className="auth-subtitle">
            Tu contraseña se ha cambiado correctamente.
          </p>
          <Link href="/" className="auth-button" style={{ textDecoration: "none" }}>
            Ir al inicio
            <span>→</span>
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="auth-page">
      <div className="auth-card">
        <div className="auth-brand">
          <span className="brand-mark">H</span>
          <span className="brand-label">HealthCore</span>
        </div>
        <h1 className="auth-title">Cambiar contraseña</h1>
        <p className="auth-subtitle">Actualiza la contraseña de tu cuenta.</p>

        <form onSubmit={handleSubmit}>
          <label className="auth-field">
            <span className="auth-field-label">Contraseña actual</span>
            <input
              type="password"
              value={currentPassword}
              onChange={(e) => setCurrentPassword(e.target.value)}
              required
              placeholder="••••••••"
            />
          </label>

          <label className="auth-field">
            <span className="auth-field-label">Nueva contraseña</span>
            <input
              type="password"
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              required
              minLength={8}
              placeholder="Mín. 8 caracteres"
            />
          </label>

          <label className="auth-field">
            <span className="auth-field-label">Confirmar nueva contraseña</span>
            <input
              type="password"
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              required
              minLength={8}
              placeholder="Repite la contraseña"
            />
          </label>

          {error && <p className="auth-error">{error}</p>}

          <button type="submit" className="auth-button" disabled={isSubmitting}>
            {isSubmitting ? "Guardando…" : "Cambiar contraseña"}
            <span>→</span>
          </button>
        </form>

        <p className="auth-footer-link">
          <Link href="/">Volver al inicio</Link>
        </p>
      </div>
    </div>
  );
}