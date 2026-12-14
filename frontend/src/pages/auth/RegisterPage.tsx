import { zodResolver } from "@hookform/resolvers/zod";
import { ArrowRight } from "lucide-react";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { Link, useNavigate } from "react-router";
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
import { useAuth } from "@/providers/AuthProvider";

const schema = z
  .object({
    full_name: z.string().trim().min(2, "Informe seu nome.").max(120),
    email: emailSchema,
    password: passwordSchema,
    confirm: z.string(),
  })
  .refine((v) => v.password === v.confirm, { path: ["confirm"], message: "As senhas não coincidem." });
type Values = z.infer<typeof schema>;

export function RegisterPage() {
  const { signIn } = useAuth();
  const navigate = useNavigate();
  const [error, setError] = useState<string | null>(null);
  const { register, handleSubmit, formState: { errors, isSubmitting } } = useForm<Values>({ resolver: zodResolver(schema) });

  const onSubmit = handleSubmit(async ({ full_name, email, password }) => {
    setError(null);
    try {
      signIn(await authApi.register({ full_name, email, password }));
      toast.success("Conta criada! Cadastre seu primeiro serviço.");
      navigate("/", { replace: true });
    } catch (err) {
      setError(getErrorMessage(err));
    }
  });

  return (
    <AuthLayout
      title="Crie sua conta"
      subtitle="Comece a monitorar suas APIs em menos de um minuto."
      footer={<>Já tem uma conta? <Link to="/login" className="font-medium text-violet-300 hover:text-violet-200">Entrar</Link></>}
    >
      <form onSubmit={onSubmit} noValidate className="space-y-4">
        <FormError message={error} />
        <Field label="Nome completo" htmlFor="full_name" error={errors.full_name?.message}>
          <Input id="full_name" autoComplete="name" placeholder="Maria Silva" aria-invalid={!!errors.full_name} {...register("full_name")} />
        </Field>
        <Field label="E-mail" htmlFor="email" error={errors.email?.message}>
          <Input id="email" type="email" autoComplete="email" placeholder="voce@empresa.com" aria-invalid={!!errors.email} {...register("email")} />
        </Field>
        <Field label="Senha" htmlFor="password" error={errors.password?.message} hint="Mínimo de 8 caracteres, com letras e números.">
          <PasswordInput id="password" autoComplete="new-password" aria-invalid={!!errors.password} {...register("password")} />
        </Field>
        <Field label="Confirmar senha" htmlFor="confirm" error={errors.confirm?.message}>
          <PasswordInput id="confirm" autoComplete="new-password" aria-invalid={!!errors.confirm} {...register("confirm")} />
        </Field>
        <Button type="submit" size="lg" className="w-full" loading={isSubmitting}>
          Criar conta <ArrowRight />
        </Button>
      </form>
    </AuthLayout>
  );
}
