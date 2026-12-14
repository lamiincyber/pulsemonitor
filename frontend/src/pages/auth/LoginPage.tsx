import { zodResolver } from "@hookform/resolvers/zod";
import { ArrowRight } from "lucide-react";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { Link, useLocation, useNavigate } from "react-router";
import { z } from "zod";

import { authApi } from "@/api/endpoints";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { getErrorMessage } from "@/lib/api";
import { emailSchema } from "@/lib/schemas";
import { AuthLayout, FormError } from "@/pages/auth/AuthLayout";
import { PasswordInput } from "@/pages/auth/PasswordInput";
import { useAuth } from "@/providers/AuthProvider";

const schema = z.object({ email: emailSchema, password: z.string().min(1, "Informe sua senha.") });
type Values = z.infer<typeof schema>;

export function LoginPage() {
  const { signIn } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [error, setError] = useState<string | null>(null);
  const { register, handleSubmit, formState: { errors, isSubmitting } } = useForm<Values>({ resolver: zodResolver(schema) });

  const onSubmit = handleSubmit(async (values) => {
    setError(null);
    try {
      signIn(await authApi.login(values));
      const from = (location.state as { from?: string } | null)?.from;
      navigate(from ?? "/", { replace: true });
    } catch (err) {
      setError(getErrorMessage(err));
    }
  });

  return (
    <AuthLayout
      title="Bem-vindo de volta"
      subtitle="Entre para acompanhar a saúde dos seus serviços."
      footer={<>Ainda não tem conta? <Link to="/register" className="font-medium text-violet-300 hover:text-violet-200">Criar conta</Link></>}
    >
      <form onSubmit={onSubmit} noValidate className="space-y-4">
        <FormError message={error} />
        <Field label="E-mail" htmlFor="email" error={errors.email?.message}>
          <Input id="email" type="email" autoComplete="email" placeholder="voce@empresa.com" aria-invalid={!!errors.email} {...register("email")} />
        </Field>
        <Field label="Senha" htmlFor="password" error={errors.password?.message}>
          <PasswordInput id="password" autoComplete="current-password" aria-invalid={!!errors.password} {...register("password")} />
        </Field>
        <div className="flex justify-end">
          <Link to="/forgot-password" className="text-xs text-muted hover:text-foreground">Esqueceu a senha?</Link>
        </div>
        <Button type="submit" size="lg" className="w-full" loading={isSubmitting}>
          Entrar <ArrowRight />
        </Button>
      </form>
    </AuthLayout>
  );
}
