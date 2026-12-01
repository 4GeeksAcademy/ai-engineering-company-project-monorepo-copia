"use client";

import { FormEvent, Suspense, useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import Link from "next/link";

const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "").replace(/\/+$/, "");

function ResetPasswordForm() {
  const router = useRouter();
  const searchParams = useSearchParams();

  const token = searchParams.get("token");

  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [error, setError] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [success, setSuccess] = useState(false);

  useEffect(() => {
    if (!token) {
      setError("Enlace inválido o expirado");
    }
  }, [token]);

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
      const response = await fetch(`${API_URL}/api/auth/reset-password`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ token, new_password: newPassword }),
      });

      if (!response.ok) {
        const payload = await response.json().catch(() => ({}));
        throw new Error(
          typeof payload.detail === "string" ? payload.detail : "Enlace inválido o expirado",
        );
      }

      setSuccess(true);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "No se pudo conectar con el servidor.");
    } finally {
      setIsSubmitting(false);
    }
  }

  if (success) {
    return (
      <div className="auth-page">
        <div className="auth-card">
          <div className="auth-brand">
            <span className="brand-mark">H</span>
            <span className="brand-label">HealthCore</span>
          </div>
          <h1 className="auth-title">Contraseña restablecida</h1>
          <p className="auth-subtitle">
            Tu contraseña se ha actualizado correctamente. Ya puedes iniciar sesión con tu nueva
            contraseña.
          </p>
          <Link href="/auth/login" className="auth-button" style={{ textDecoration: "none" }}>
            Iniciar sesión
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
        <h1 className="auth-title">Restablecer contraseña</h1>
        <p className="auth-subtitle">Elige una contraseña nueva para tu cuenta.</p>

        <form onSubmit={handleSubmit}>
          <label className="auth-field">
            <span className="auth-field-label">Nueva contraseña</span>
            <input
              type="password"
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              required
              minLength={8}
              disabled={!token}
              placeholder="Mín. 8 caracteres"
            />
          </label>

          <label className="auth-field">
            <span className="auth-field-label">Confirmar contraseña</span>
            <input
              type="password"
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              required
              minLength={8}
              disabled={!token}
              placeholder="Repite la contraseña"
            />
          </label>

          {error && <p className="auth-error">{error}</p>}

          <button
            type="submit"
            className="auth-button"
            disabled={isSubmitting || !token}
          >
            {isSubmitting ? "Guardando…" : "Restablecer contraseña"}
            <span>→</span>
          </button>
        </form>

        <p className="auth-footer-link">
          <Link href="/auth/login">Volver a iniciar sesión</Link>
        </p>
      </div>
    </div>
  );
}

export default function ResetPasswordPage() {
  return (
    <Suspense>
      <ResetPasswordForm />
    </Suspense>
  );
}