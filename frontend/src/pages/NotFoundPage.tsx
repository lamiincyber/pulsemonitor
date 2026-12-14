import { Link } from "react-router";

import { LogoMark } from "@/components/common/Logo";
import { Button } from "@/components/ui/button";

export function NotFoundPage() {
  return (
    <div className="grid min-h-[70dvh] place-items-center text-center">
      <div>
        <LogoMark className="mx-auto mb-5" />
        <p className="font-mono text-sm text-violet-300">404</p>
        <h1 className="mt-2 text-2xl font-semibold">Página não encontrada</h1>
        <p className="mt-2 text-sm text-muted">O endereço acessado não existe ou foi removido.</p>
        <Button asChild className="mt-6"><Link to="/">Voltar ao dashboard</Link></Button>
      </div>
    </div>
  );
}
