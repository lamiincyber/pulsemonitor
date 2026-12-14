import { zodResolver } from "@hookform/resolvers/zod";
import { Copy, ExternalLink, Globe, Lock } from "lucide-react";
import { useForm } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";

import { DemoBadge } from "@/components/common/DemoBadge";
import { accountApi } from "@/api/endpoints";
import { PageHeader } from "@/components/common/PageHeader";
import { ServiceStatusBadge } from "@/components/common/status";
import { EmptyState } from "@/components/common/states";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Switch } from "@/components/ui/switch";
import { useServiceMutations, useServices } from "@/hooks/queries";
import { getErrorMessage } from "@/lib/api";
import { useAuth } from "@/providers/AuthProvider";
import type { Service } from "@/types/api";

const schema = z.object({
  status_page_slug: z.string().trim().toLowerCase().refine((v) => v === "" || /^[a-z0-9]+(-[a-z0-9]+)*$/.test(v), "Use letras minúsculas, números e hífens.")
    .refine((v) => v === "" || (v.length >= 3 && v.length <= 60), "Entre 3 e 60 caracteres."),
  status_page_title: z.string().trim().max(120, "Máximo de 120 caracteres."),
});
type Values = z.infer<typeof schema>;

function toPayload(service: Service, is_public: boolean) {
  const { name, url, description, http_method, expected_status_code, interval_seconds, timeout_seconds, is_active } = service;
  return { name, url, description, http_method, expected_status_code, interval_seconds, timeout_seconds, is_active, is_public };
}

export function StatusPageSettingsPage() {
  const { user, setUser } = useAuth();
  const services = useServices({ page: 1, page_size: 100 });
  const { update } = useServiceMutations();
  const { register, handleSubmit, formState: { errors, isSubmitting, isDirty }, reset } = useForm<Values>({
    resolver: zodResolver(schema),
    values: { status_page_slug: user?.status_page_slug ?? "", status_page_title: user?.status_page_title ?? "" },
  });

  const publicUrl = user?.status_page_slug ? `${window.location.origin}/status/${user.status_page_slug}` : null;

  const onSubmit = handleSubmit(async (values) => {
    try {
      const updated = await accountApi.updateStatusPage({
        status_page_slug: values.status_page_slug || null,
        status_page_title: values.status_page_title || null,
      });
      setUser(updated);
      reset(values);
      toast.success(updated.status_page_slug ? "Status page publicada." : "Status page desativada.");
    } catch (error) {
      toast.error(getErrorMessage(error));
    }
  });

  const togglePublic = (service: Service, value: boolean) =>
    update.mutate({ id: service.id, body: toPayload(service, value) }, { onError: (e) => toast.error(getErrorMessage(e)) });

  return (
    <>
      <PageHeader
        title="Status Page"
        description="Uma página pública para seus usuários acompanharem a disponibilidade dos serviços."
        actions={publicUrl && (
          <Button variant="secondary" asChild>
            <a href={publicUrl} target="_blank" rel="noreferrer"><ExternalLink /> Abrir página pública</a>
          </Button>
        )}
      />
      <div className="grid gap-6 lg:grid-cols-[380px_1fr]">
        <Card className="h-fit">
          <CardHeader>
            <div>
              <CardTitle>Endereço e título</CardTitle>
              <CardDescription>Deixe o endereço vazio para desativar a página.</CardDescription>
            </div>
          </CardHeader>
          <form onSubmit={onSubmit} noValidate className="space-y-4 p-5">
            <Field label="Endereço" htmlFor="slug" error={errors.status_page_slug?.message} hint={`${window.location.host}/status/<endereço>`}>
              <Input id="slug" placeholder="minha-empresa" className="font-mono text-[13px]" aria-invalid={!!errors.status_page_slug} {...register("status_page_slug")} />
            </Field>
            <Field label="Título" htmlFor="title" error={errors.status_page_title?.message}>
              <Input id="title" placeholder="Status da Minha Empresa" {...register("status_page_title")} />
            </Field>
            <Button type="submit" className="w-full" loading={isSubmitting} disabled={!isDirty}>Salvar</Button>
            {publicUrl && (
              <div className="flex items-center gap-2 rounded-lg border border-border bg-background/60 p-2.5">
                <Globe className="size-4 shrink-0 text-success" />
                <span className="flex-1 truncate font-mono text-xs">{publicUrl}</span>
                <Button type="button" variant="ghost" size="icon-sm" aria-label="Copiar link"
                  onClick={() => navigator.clipboard.writeText(publicUrl).then(() => toast.success("Link copiado."))}>
                  <Copy />
                </Button>
              </div>
            )}
          </form>
        </Card>

        <Card>
          <CardHeader className="pb-4">
            <div>
              <CardTitle>Serviços exibidos</CardTitle>
              <CardDescription>Apenas nome, descrição, status e disponibilidade são públicos — nunca a URL.</CardDescription>
            </div>
          </CardHeader>
          {services.data?.items.length ? (
            <ul className="divide-y divide-border border-t border-border">
              {services.data.items.map((service) => (
                <li key={service.id} className="flex items-center gap-4 px-5 py-3.5">
                  {service.is_public ? <Globe className="size-4 text-accent" /> : <Lock className="size-4 text-subtle" />}
                  <div className="min-w-0 flex-1">
                    <p className="flex items-center gap-2 text-sm font-medium">
                      <span className="truncate">{service.name}</span>
                      {service.is_demo && <DemoBadge />}
                    </p>
                    <p className="text-xs text-subtle">
                      {service.is_demo ? "Dados demonstrativos nunca aparecem na página pública" : service.is_public ? "Visível publicamente" : "Privado"}
                    </p>
                  </div>
                  <ServiceStatusBadge status={service.status} />
                  <Switch checked={service.is_public && !service.is_demo} disabled={service.is_demo} onCheckedChange={(v) => togglePublic(service, v)} aria-label={`Exibir ${service.name} publicamente`} />
                </li>
              ))}
            </ul>
          ) : (
            <EmptyState icon={Globe} title="Nenhum serviço" description="Cadastre serviços para escolher quais aparecem na status page." />
          )}
        </Card>
      </div>
    </>
  );
}

