"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useState } from "react";
import { Plus, Search, ShieldCheck, ShieldOff } from "lucide-react";
import { toast } from "sonner";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { Textarea } from "@/components/ui/textarea";
import { api } from "@/lib/api";

export default function DiscoverAgentsPage() {
  const qc = useQueryClient();
  const [search, setSearch] = useState("");
  const [availability, setAvailability] = useState<string>("ALL");
  const [capability, setCapability] = useState<string>("ALL");
  const [open, setOpen] = useState(false);

  const [newName, setNewName] = useState("");
  const [newRole, setNewRole] = useState("analyst");
  const [newOwner, setNewOwner] = useState("owner-custom-test");
  const [newCaps, setNewCaps] = useState("procurement_matching, document_extraction");
  const [newDesc, setNewDesc] = useState("");

  const agentsQ = useQuery({
    queryKey: ["agents", search, availability, capability],
    queryFn: () =>
      api.listAgents({
        search: search || undefined,
        availability: availability === "ALL" ? undefined : availability,
        capability: capability === "ALL" ? undefined : capability,
      }),
  });

  const registerMut = useMutation({
    mutationFn: () =>
      api.registerAgent({
        display_name: newName,
        role: newRole,
        owner_id: newOwner,
        capabilities: newCaps
          .split(",")
          .map((s) => s.trim())
          .filter(Boolean),
        description: newDesc || "Registered test agent",
      }),
    onSuccess: (ag) => {
      toast.success(`Registered ${ag.display_name} with Ed25519 keypair`);
      qc.invalidateQueries({ queryKey: ["agents"] });
      setOpen(false);
      setNewName("");
      setNewDesc("");
    },
    onError: (err: Error) => toast.error(err.message),
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Discover Agents</h1>
          <p className="text-sm text-muted-foreground">
            Inspect Agent Passports, verified capabilities, ownership, permissions, and reputation.
          </p>
        </div>

        <Dialog open={open} onOpenChange={setOpen}>
          <DialogTrigger className={buttonVariants()}>
            <Plus className="mr-2 h-4 w-4" />
            Register Test Agent
          </DialogTrigger>
          <DialogContent>
            <DialogHeader>
              <DialogTitle>Register Synthetic Test Agent</DialogTitle>
              <DialogDescription>
                Generates an Ed25519 keypair server-side and isolates the private key from the UI.
              </DialogDescription>
            </DialogHeader>
            <div className="space-y-3 py-2">
              <Input
                placeholder="Display name (e.g., Vega)"
                value={newName}
                onChange={(e) => setNewName(e.target.value)}
              />
              <Select value={newRole} onValueChange={(v) => v && setNewRole(v)}>
                <SelectTrigger>
                  <SelectValue placeholder="Role" />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="analyst">Analyst</SelectItem>
                  <SelectItem value="verifier">Verifier</SelectItem>
                  <SelectItem value="coordinator">Coordinator</SelectItem>
                  <SelectItem value="specialist">Specialist</SelectItem>
                </SelectContent>
              </Select>
              <Input
                placeholder="Owner ID (e.g., owner-vega-lab)"
                value={newOwner}
                onChange={(e) => setNewOwner(e.target.value)}
              />
              <Input
                placeholder="Capabilities (comma-separated)"
                value={newCaps}
                onChange={(e) => setNewCaps(e.target.value)}
              />
              <Textarea
                placeholder="Agent description"
                value={newDesc}
                onChange={(e) => setNewDesc(e.target.value)}
              />
            </div>
            <DialogFooter>
              <Button
                onClick={() => registerMut.mutate()}
                disabled={!newName.trim() || registerMut.isPending}
              >
                {registerMut.isPending ? "Registering..." : "Register Agent"}
              </Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>
      </div>

      {/* Filters */}
      <div className="grid gap-3 sm:grid-cols-3">
        <div className="relative">
          <Search className="absolute left-3 top-2.5 h-4 w-4 text-muted-foreground" />
          <Input
            className="pl-9"
            placeholder="Search agents..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
        <Select value={capability} onValueChange={(v) => v && setCapability(v)}>
          <SelectTrigger>
            <SelectValue placeholder="Filter capability" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="ALL">All Capabilities</SelectItem>
            <SelectItem value="task_coordination">task_coordination</SelectItem>
            <SelectItem value="procurement_matching">procurement_matching</SelectItem>
            <SelectItem value="independent_verification">independent_verification</SelectItem>
          </SelectContent>
        </Select>
        <Select value={availability} onValueChange={(v) => v && setAvailability(v)}>
          <SelectTrigger>
            <SelectValue placeholder="Availability" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="ALL">All Availability</SelectItem>
            <SelectItem value="AVAILABLE">AVAILABLE</SelectItem>
            <SelectItem value="BUSY">BUSY</SelectItem>
            <SelectItem value="OFFLINE">OFFLINE</SelectItem>
          </SelectContent>
        </Select>
      </div>

      {/* Agent Cards */}
      {agentsQ.isLoading ? (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          <Skeleton className="h-56 w-full" />
          <Skeleton className="h-56 w-full" />
          <Skeleton className="h-56 w-full" />
        </div>
      ) : (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {agentsQ.data?.map((ag) => (
            <Card key={ag.id} className="flex flex-col justify-between">
              <CardHeader className="space-y-3">
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-3">
                    <Avatar>
                      <AvatarFallback>{ag.avatar}</AvatarFallback>
                    </Avatar>
                    <div>
                      <CardTitle className="text-base">{ag.display_name}</CardTitle>
                      <CardDescription className="text-xs">
                        {ag.role} · {ag.id}
                      </CardDescription>
                    </div>
                  </div>
                  <Badge variant={ag.is_suspended ? "destructive" : "secondary"}>
                    {ag.reputation_score} / 100
                  </Badge>
                </div>
                <p className="text-xs text-muted-foreground line-clamp-2">
                  {ag.description}
                </p>
              </CardHeader>
              <CardContent className="space-y-3">
                <div className="flex flex-wrap gap-1.5">
                  {ag.capabilities.map((c) => (
                    <Badge key={c.capability} variant="outline" className="text-[11px]">
                      {c.capability}
                    </Badge>
                  ))}
                </div>
                <div className="flex items-center justify-between text-xs text-muted-foreground pt-2 border-t border-border/60">
                  <span className="flex items-center gap-1">
                    {ag.is_suspended ? (
                      <>
                        <ShieldOff className="h-3.5 w-3.5 text-destructive" />
                        Suspended
                      </>
                    ) : (
                      <>
                        <ShieldCheck className="h-3.5 w-3.5 text-emerald-500" />
                        {ag.availability}
                      </>
                    )}
                  </span>
                  <Link
                    href={`/agents/${ag.id}`}
                    className={buttonVariants({ variant: "ghost", size: "sm" })}
                  >
                    Inspect Passport →
                  </Link>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
