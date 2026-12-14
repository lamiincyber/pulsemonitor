import { zodResolver } from "@hookform/resolvers/zod";
import { MailCheck } from "lucide-react";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { Link, useNavigate, useSearchParams } from "react-router";
import { toast } from "sonner";
import { z } from "zod";

import { authApi } from "@/api/endpoints";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { getErrorMessage } from "@/lib/api";
import { emailSchema, passwordSchema } from "@/lib/schemas";
import { AuthLayout, FormError } from "@/pages/auth/AuthLayout";
import { PasswordInput } from "@/pages/auth/PasswordInput";

const backToLogin = <Link to="/login" className="font-medium text-violet-300 hover:text-violet-200">Voltar para o login</Link>;

export function ForgotPasswordPage() {
  const [sent, setSent] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const schema = z.object({ email: emailSchema });
  const { register, handleSubmit, formState: { errors, isSubmitting } } = useForm<{ email: string }>({ resolver: zodResolver(schema) });

  const onSubmit = handleSubmit(async ({ email }) => {
    setError(null);
    try {
      setSent((await authApi.forgotPassword(email)).message);
    } catch (err) {
      setError(getErrorMessage(err));
    }
  });

  return (
    <AuthLayout title="Recuperar senha" subtitle="Enviaremos um link para você criar uma nova senha." footer={backToLogin}>
      {sent ? (
        <div className="rounded-xl border border-success/25 bg-success/10 p-5 text-sm">
          <MailCheck className="mb-3 size-6 text-success" />
          <p>{sent}</p>
          <p className="mt-2 text-xs text-muted">O link expira em 30 minutos.</p>
        </div>
      ) : (
        <form onSubmit={onSubmit} noValidate className="space-y-4">
          <FormError message={error} />
          <Field label="E-mail" htmlFor="email" error={errors.email?.message}>
            <Input id="email" type="email" autoComplete="email" aria-invalid={!!errors.email} {...register("email")} />
          </Field>
          <Button type="submit" size="lg" className="w-full" loading={isSubmitting}>Enviar link</Button>
        </form>
      )}
    </AuthLayout>
  );
}

export function ResetPasswordPage() {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const token = params.get("token") ?? "";
  const [error, setError] = useState<string | null>(token ? null : "Link inválido: token ausente.");
  const schema = z
    .object({ password: passwordSchema, confirm: z.string() })
    .refine((v) => v.password === v.confirm, { path: ["confirm"], message: "As senhas não coincidem." });
  const { register, handleSubmit, formState: { errors, isSubmitting } } = useForm<z.infer<typeof schema>>({ resolver: zodResolver(schema) });

  const onSubmit = handleSubmit(async ({ password }) => {
    setError(null);
    try {
      const { message } = await authApi.resetPassword(token, password);
      toast.success(message);
      navigate("/login", { replace: true });
    } catch (err) {
      setError(getErrorMessage(err));
    }
  });

  return (
    <AuthLayout title="Nova senha" subtitle="Escolha uma senha forte para sua conta." footer={backToLogin}>
      <form onSubmit={onSubmit} noValidate className="space-y-4">
        <FormError message={error} />
        <Field label="Nova senha" htmlFor="password" error={errors.password?.message}>
          <PasswordInput id="password" autoComplete="new-password" {...register("password")} />
        </Field>
        <Field label="Confirmar senha" htmlFor="confirm" error={errors.confirm?.message}>
          <PasswordInput id="confirm" autoComplete="new-password" {...register("confirm")} />
        </Field>
        <Button type="submit" size="lg" className="w-full" loading={isSubmitting} disabled={!token}>Redefinir senha</Button>
      </form>
    </AuthLayout>
  );
}
