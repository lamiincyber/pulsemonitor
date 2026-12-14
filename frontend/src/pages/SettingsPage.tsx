import { zodResolver } from "@hookform/resolvers/zod";
import { useForm, Controller } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";

import { accountApi } from "@/api/endpoints";
import { PageHeader } from "@/components/common/PageHeader";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Field } from "@/components/ui/field";
import { Input, NativeSelect } from "@/components/ui/input";
import { Switch } from "@/components/ui/switch";
import { getErrorMessage, tokenStorage } from "@/lib/api";
import { passwordSchema } from "@/lib/schemas";
import { fmt } from "@/lib/utils";
import { PasswordInput } from "@/pages/auth/PasswordInput";
import { useAuth } from "@/providers/AuthProvider";
import type { User } from "@/types/api";

function Section({ title, description, children }: { title: string; description: string; children: React.ReactNode }) {
  return (
    <Card>
      <CardHeader>
        <div>
          <CardTitle>{title}</CardTitle>
          <CardDescription>{description}</CardDescription>
        </div>
      </CardHeader>
      <div className="p-5">{children}</div>
    </Card>
  );
}

function ProfileForm({ user, onSaved }: { user: User; onSaved: (u: User) => void }) {
  const schema = z.object({ full_name: z.string().trim().min(2, "Mínimo de 2 caracteres.").max(120) });
  const { register, handleSubmit, reset, formState: { errors, isSubmitting, isDirty } } = useForm<z.infer<typeof schema>>({
    resolver: zodResolver(schema), defaultValues: { full_name: user.full_name },
  });
  return (
    <form noValidate className="space-y-4" onSubmit={handleSubmit(async ({ full_name }) => {
      try {
        const updated = await accountApi.updateProfile(full_name);
        onSaved(updated); reset({ full_name: updated.full_name }); toast.success("Nome atualizado.");
      } catch (e) { toast.error(getErrorMessage(e)); }
    })}>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Nome" htmlFor="full_name" error={errors.full_name?.message}>
          <Input id="full_name" {...register("full_name")} />
        </Field>
        <Field label="E-mail" htmlFor="email" hint={`Conta criada em ${fmt.dateTime(user.created_at)}`}>
          <Input id="email" value={user.email} disabled readOnly />
        </Field>
      </div>
      <Button type="submit" loading={isSubmitting} disabled={!isDirty}>Salvar nome</Button>
    </form>
  );
}

function PasswordForm({ onChanged }: { onChanged: (u: User) => void }) {
  const schema = z.object({ current_password: z.string().min(1, "Informe a senha atual."), new_password: passwordSchema, confirm: z.string() })
    .refine((v) => v.new_password === v.confirm, { path: ["confirm"], message: "As senhas não coincidem." });
  const { register, handleSubmit, reset, formState: { errors, isSubmitting } } = useForm<z.infer<typeof schema>>({ resolver: zodResolver(schema) });
  return (
    <form noValidate className="space-y-4" onSubmit={handleSubmit(async ({ current_password, new_password }) => {
      try {
        const response = await accountApi.changePassword({ current_password, new_password });
        tokenStorage.set(response.access_token);
        onChanged(response.user);
        reset({ current_password: "", new_password: "", confirm: "" });
        toast.success("Senha alterada. Outras sessões foram encerradas.");
      } catch (e) { toast.error(getErrorMessage(e)); }
    })}>
      <div className="grid gap-4 sm:grid-cols-3">
        <Field label="Senha atual" htmlFor="current_password" error={errors.current_password?.message}>
          <PasswordInput id="current_password" autoComplete="current-password" {...register("current_password")} />
        </Field>
        <Field label="Nova senha" htmlFor="new_password" error={errors.new_password?.message}>
          <PasswordInput id="new_password" autoComplete="new-password" {...register("new_password")} />
        </Field>
        <Field label="Confirmar" htmlFor="confirm" error={errors.confirm?.message}>
          <PasswordInput id="confirm" autoComplete="new-password" {...register("confirm")} />
        </Field>
      </div>
      <Button type="submit" loading={isSubmitting}>Alterar senha</Button>
    </form>
  );
}

function PreferencesForm({ user, onSaved }: { user: User; onSaved: (u: User) => void }) {
  const schema = z.object({
    failure_threshold: z.coerce.number<string>().int().min(1).max(10),
    default_interval_seconds: z.coerce.number<string>().int().min(30).max(86400),
    default_timeout_seconds: z.coerce.number<string>().int().min(1, "Mínimo 1s.").max(30, "Máximo 30s."),
    notify_on_recovery: z.boolean(),
  }).refine((v) => v.default_timeout_seconds < v.default_interval_seconds, { path: ["default_timeout_seconds"], message: "Deve ser menor que o intervalo." });
  const { register, handleSubmit, control, reset, formState: { errors, isSubmitting, isDirty } } =
    useForm<z.input<typeof schema>, unknown, z.output<typeof schema>>({
      resolver: zodResolver(schema),
      defaultValues: {
        failure_threshold: String(user.failure_threshold),
        default_interval_seconds: String(user.default_interval_seconds),
        default_timeout_seconds: String(user.default_timeout_seconds),
        notify_on_recovery: user.notify_on_recovery,
      },
    });
  return (
    <form noValidate className="space-y-5" onSubmit={handleSubmit(async (values) => {
      try {
        const updated = await accountApi.updatePreferences(values);
        onSaved(updated);
        reset({ ...values, failure_threshold: String(values.failure_threshold), default_interval_seconds: String(values.default_interval_seconds), default_timeout_seconds: String(values.default_timeout_seconds) });
        toast.success("Preferências salvas.");
      } catch (e) { toast.error(getErrorMessage(e)); }
    })}>
      <div className="grid gap-4 sm:grid-cols-3">
        <Field label="Falhas para abrir incidente" htmlFor="failure_threshold" hint="Falhas consecutivas antes de marcar como offline.">
          <NativeSelect id="failure_threshold" {...register("failure_threshold")}>
            {Array.from({ length: 10 }, (_, i) => i + 1).map((n) => <option key={n} value={n}>{n} {n === 1 ? "falha" : "falhas"}</option>)}
          </NativeSelect>
        </Field>
        <Field label="Intervalo padrão" htmlFor="default_interval_seconds" hint="Usado em novos serviços.">
          <NativeSelect id="default_interval_seconds" {...register("default_interval_seconds")}>
            {[30, 60, 120, 300, 600, 1800, 3600].map((s) => <option key={s} value={s}>{fmt.interval(s)}</option>)}
          </NativeSelect>
        </Field>
        <Field label="Timeout padrão (s)" htmlFor="default_timeout_seconds" error={errors.default_timeout_seconds?.message}>
          <Input id="default_timeout_seconds" type="number" min={1} max={30} {...register("default_timeout_seconds")} />
        </Field>
      </div>
      <Controller control={control} name="notify_on_recovery" render={({ field }) => (
        <label className="flex cursor-pointer items-center justify-between gap-4 rounded-lg border border-border p-4">
          <div>
            <p className="text-sm font-medium">Notificar recuperação</p>
            <p className="text-xs text-muted">Receber um alerta quando um serviço voltar a operar.</p>
          </div>
          <Switch checked={field.value} onCheckedChange={field.onChange} aria-label="Notificar recuperação" />
        </label>
      )} />
      <Button type="submit" loading={isSubmitting} disabled={!isDirty}>Salvar preferências</Button>
    </form>
  );
}

export function SettingsPage() {
  const { user, setUser } = useAuth();
  if (!user) return null;
  return (
    <>
      <PageHeader title="Configurações" description="Dados da conta, segurança e preferências de monitoramento." />
      <div className="space-y-6">
        <Section title="Dados da conta" description="Informações básicas do seu perfil."><ProfileForm user={user} onSaved={setUser} /></Section>
        <Section title="Preferências de monitoramento" description="Como incidentes são detectados e os padrões de novos serviços."><PreferencesForm user={user} onSaved={setUser} /></Section>
        <Section title="Segurança" description="Ao alterar a senha, todas as outras sessões são encerradas."><PasswordForm onChanged={setUser} /></Section>
      </div>
    </>
  );
}
