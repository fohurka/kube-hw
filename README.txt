Hibatűrés és alkalmazás-helyreállítás – Magyarázat (7.3. szakasz)
====================================================================

1. Mi a Deployment szerepe?
A Deployment a állapotmentes (stateless) alkalmazás-Podok kívánt állapotát
kezeli. Deklaratív frissítéseket, gördülő frissítési (rolling update) és
visszaállítási (rollback) stratégiákat biztosít, valamint egy mögöttes
ReplicaSet segítségével gondoskodik arról, hogy az előírt számú egészséges
Pod-replika folyamatosan fusson.

2. Mi a ReplicaSet szerepe?
A ReplicaSet feladata, hogy adott időpillanatban stabil számú Pod-replika
futását biztosítsa. Folyamatosan figyeli a klasztert, és létrehoz vagy töröl
Podokat annak érdekében, hogy a címkékkel illeszkedő futó Podok száma
megegyezzen a kívánt replikaszámmal.

3. Mi a Service szerepe?
A Service stabil virtuális IP-címet (ClusterIP / NodePort) és DNS-nevet
(pl. python-backend.cys05y.svc.cluster.local vagy python-backend) biztosít
a címkék alapján kiválasztott, dinamikusan változó Podok halmaza elé. Amikor
a Podok újraindulnak vagy a HPA skálázza őket, a Pod IP-címek megváltoznak,
de a Service automatikusan frissíti az Endpointokat, így a kliensek (Nginx
és a terhelésgenerátor) mindig elérik az egészséges Podokat.

4. Miért nem teszi tönkre véglegesen az alkalmazást egy Pod törlése?
A Podokat a Deploymenthez tartozó ReplicaSet felügyeli. Amikor egy Pod
törlésre kerül, a ReplicaSet vezérlő azonnal észleli, hogy az aktuális
replikaszám kisebb a kívántnál, és ütemez egy új csere-Podot. Közben a
Service eltávolítja a leálló Podot az Endpointok közül, és a forgalmat a
megmaradt egészséges replikákra irányítja (a python-backend esetében,
amelyből legalább 2 replika fut, ez leállás nélkül történik).

5. Mi történik a HPA replikaszámával, amikor törlünk egy Python Podot?
Egyetlen Pod törlése közvetlenül nem változtatja meg a HPA kívánt
replikaszámát: a ReplicaSet azonnal létrehoz egy csere-Podot, hogy
helyreállítsa az aktuális kívánt darabszámot (például 2-t, vagy azt a
számot, amire a HPA korábban skálázott). Amíg az új Pod elindul, a
megmaradt Podokon átmenetileg kissé nagyobb CPU-terhelés jelentkezhet; ha az
átlagos CPU-kihasználtság tartósan az 50%-os célérték fölé emelkedik, a HPA
átmenetileg felfelé skálázhat, majd a terhelés normalizálódása után
visszaskáláz.
