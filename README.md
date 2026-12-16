# Kétszintű felhőalapú webalkalmazás

Jáni Kristóf (CYS05Y)

Kétszintű webalkalmazás Nginx reverse-proxy frontenddel, kétüzemmódú Python/Flask backenddel és terhelésgenerátorral, Kubernetes Horizontal Pod Autoscaling (HPA) skálázással és Helm charttal (`webapp`), a `cys05y` névtérben telepítve, saját otthoni szerveren futtatva.

---

## 1. Alkalmazás áttekintése

Az alkalmazás három Kubernetes workloadból áll a `cys05y` névtérben:

1. **Nginx frontend (`nginx-frontend`)**: Egy statikus HTML oldalt szolgál ki (`/`), és az API-kéréseket (`/api/message`, `/api/info`, `/api/compute`, `/health`) Kubernetes Service DNS-en keresztül (`http://python-backend:5000`) továbbítja a Python backend felé. Kívülről a `30080`-as `NodePort` porton érhető el.
2. **Python backend (`python-backend`)**: Flask HTTP szerver (`APP_MODE=server`), amely a `/api/message`, `/api/info`, `/api/compute` és `/health` végpontokat biztosítja. Kezdetben 2 replikával fut, amelyet a `python-hpa` 2 és 5 replika között skáláz.
3. **Python terhelésgenerátor (`python-load-generator`)**: Pontosan ugyanazt a Docker image-et használja, mint a backend, `APP_MODE=load-generator` módban. A `load-generator-config` ConfigMap-ből olvassa be a `BACKEND_URL`, `REQUEST_INTERVAL`, `COMPUTE_DURATION` és `CONCURRENT_REQUESTS` paramétereket, és párhuzamos `/api/compute` kéréseket küld a `http://python-backend:5000` címre.

---

## 2. Architektúra

```mermaid
flowchart LR
    Client["Böngésző / HTTP kliens"] -->|"NodePort :30080"| NginxSvc["Service: nginx-frontend (NodePort 80:30080)"]
    NginxSvc --> NginxPod["Pod: nginx-frontend (1 replika)"]
    NginxCM["ConfigMap: nginx-config"] -.->|"nginx.conf & index.html"| NginxPod
    NginxPod -->|"http://python-backend:5000"| PySvc["Service: python-backend (ClusterIP :5000)"]
    LoadPod["Pod: python-load-generator (1 replika)"] -->|"http://python-backend:5000/api/compute"| PySvc
    LoadCM["ConfigMap: load-generator-config"] -.->|"envFrom"| LoadPod
    PySvc --> PyPods["Podok: python-backend (2–5 replika)"]
    HPA["HPA: python-hpa (CPU 50%, 2–5)"] -.->|"skálázza"| PyPods
```

---

## 3. Docker image létrehozása

A közös Python image (`python-homework:1.0`) felépítése:

```bash
docker build -t python-homework:1.0 ./python-app
```

A szerverre k3s van telepítve, ezért importálni kell a klaszterbe:

```bash
docker save python-homework:1.0 | sudo k3s ctr images import -
```

Gördülő frissítés (rolling update) teszteléséhez (8.2. szakasz) módosítsd a `/api/message` válaszát a `python-app/app.py` fájlban, majd készítsd el a `python-homework:2.0` verziót:

```bash
docker build -t python-homework:2.0 ./python-app
docker save python-homework:2.0 | sudo k3s ctr images import -
kubectl set image deployment/python-backend python-backend=python-homework:2.0 -n cys05y
kubectl rollout status deployment/python-backend -n cys05y
```

---

## 4. Kubernetes telepítés (YAML manifestekkel)

Telepítés a `k8s/` könyvtárban található önálló YAML manifestek segítségével:

```bash
kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/python-deployment.yaml
kubectl apply -f k8s/python-service.yaml
kubectl apply -f k8s/python-hpa.yaml
kubectl apply -f k8s/nginx-configmap.yaml
kubectl apply -f k8s/nginx-deployment.yaml
kubectl apply -f k8s/nginx-service.yaml
kubectl apply -f k8s/load-generator-configmap.yaml
kubectl apply -f k8s/load-generator-deployment.yaml
```

![YAML manifestek alkalmazása](screenshots/yaml_apply.png)

Az összes erőforrás ellenőrzése:

```bash
kubectl get all -n cys05y
```

![Erőforrások ellenőrzése](screenshots/yaml_apply_check.png)

Böngészőből ellenőrizve, a két screenshoton két különböző backend hostname-mel:

![Elso hostname](screenshots/web_check1.png)
![Masodik hostname](screenshots/web_check2.png)

### Nginx módosítása
A configMap-ben módosítva a html-t:

```bash
kubectl apply -f k8s/nginx-configmap.yaml
kubectl rollout restart deployment/nginx-frontend -n cys05y
```
![Modified nginx](screenshots/modified_nginx.png)

### Python backend módosítása
```bash
docker build -t python-homework:2.0 ./python-app
docker save python-homework:2.0 | sudo k3s ctr images import -
kubectl set image deployment/python-backend python-backend=python-homework:2.0 -n cys05y
kubectl rollout status deployment/python-backend -n cys05y
```
![Modified python](screenshots/modified_python.png)

### Load generator módosítása
```bash
kubectl apply -f k8s/load-generator-configmap.yaml
kubectl rollout restart deployment/python-load-generator -n cys05y
```
Ennek eredménye a HPA fejezetben látható

---

## 5. Terhelésgenerálás

A `load-generator-config` ConfigMap a `python-load-generator` konténerbe injektált környezeti változókon keresztül szabályozza a terhelést:

| Paraméter | Leírás | Kezdeti érték |
| --- | --- | --- |
| `BACKEND_URL` | Python backend ClusterIP Service URL | `http://python-backend:5000` |
| `REQUEST_INTERVAL` | Kéréscsomagok közötti várakozási idő (másodperc) | `1` |
| `COMPUTE_DURATION` | Egy `/api/compute` számítás időtartama (másodperc) | `5` |
| `CONCURRENT_REQUESTS` | Egyidejű kérések száma csomagonként | `3` |

### Kísérletek

1. **Alacsony terhelés**: `REQUEST_INTERVAL="5"`, `COMPUTE_DURATION="0.1"`, `CONCURRENT_REQUESTS="2"` -> Alacsony CPU-kihasználtság, a HPA 2 replikán tartja a backendet.
2. **Közepes terhelés**: `REQUEST_INTERVAL="5"`, `COMPUTE_DURATION="0.5"`, `CONCURRENT_REQUESTS="3"` -> Mérsékelten megnövekedett CPU-kihasználtság.
3. **Magas terhelés**: `REQUEST_INTERVAL="2.5"`, `COMPUTE_DURATION="0.5"`, `CONCURRENT_REQUESTS="7"` -> Jelentős CPU-terhelés, a HPA felfelé skálázza a `python-backend` Podokat (legfeljebb 5 replikáig).

A `k8s/load-generator-configmap.yaml` módosítása és alkalmazása után újra kell indítani a Deploymentet, hogy a futó konténer átvegye az új környezeti változókat:

```bash
kubectl apply -f k8s/load-generator-configmap.yaml
kubectl rollout restart deployment/python-load-generator -n cys05y
```

---

## 6. Erőforrás-menedzsment

| Komponens | CPU kérés (request) | CPU korlát (limit) | Memória kérés (request) | Memória korlát (limit) |
| --- | --- | --- | --- | --- |
| `python-backend` | `100m` | `500m` | `128Mi` | `256Mi` |
| `nginx-frontend` | `50m` | `250m` | `64Mi` | `128Mi` |
| `python-load-generator` | `50m` | `200m` | `64Mi` | `128Mi` |

Élő erőforrás-használat figyelése:

```bash
kubectl top pods -n cys05y
kubectl top nodes
```

### Erőforrás-kezelési kérdések és válaszok

1. **CPU request vs. CPU limit**: A *request* a Pod ütemezéséhez garantált minimális CPU-kapacitás; a *limit* a felső korlát, amelynél többet a konténer nem fogyaszthat.
2. **CPU limit túllépése**: A CPU compressible erőforrás; ha a konténer több CPU-t próbál használni a limitnél, a Linux CFS ütemező visszafogja (throttle-öli) a futását, de a konténer nem áll le.
3. **Memória limit túllépése**: A memória nem tömöríthető erőforrás; a limit túllépésekor a Linux kernel OOM killer mechanizmusa leállítja a folyamatot.
4. **Miért fontos a CPU request a HPA számára?**: A HPA a CPU-kihasználtságot százalékosan az `(aktuális CPU-használat / CPU request) * 100%` képlettel számolja. CPU request megadása nélkül a HPA nem tudja kiszámítani a kihasználtságot.
5. **Melyik komponens fogyasztja a legtöbb CPU-t magas terhelés alatt?**: A `python-backend`, mivel az végzi a számításigényes prímszámkeresést, míg a `python-load-generator` főként hálózati I/O-ra várakozik.

---

## 7. Horizontal Pod Autoscaling (HPA)

A `python-hpa` (`autoscaling/v2`) a `Deployment/python-backend` erőforrást célozza `minReplicas: 2`, `maxReplicas: 5` és `averageUtilization: 50` beállításokkal (a `100m` CPU request 50%-a, azaz Podonként `50m` az átlagos célérték).

### A kísérlet – Minimum replikaszám

Alacsony terhelés mellett a `kubectl get hpa -n cys05y` 2 replikát mutat. (ld. 5. pont alacsony terhelés)

![A kísérlet – HPA és Pod állapot (kubectl)](screenshots/A_test.png)
![A kísérlet – Podok és erőforrás-használat (k9s)](screenshots/A_test_k9s.png)

### B kísérlet – Felskálázás

Magas terhelés esetén a CPU-kihasználtság 50% fölé emelkedik, és a HPA növeli a `python-backend` replikák számát (legfeljebb 5-ig). (ld. 5. pont magas terhelés)

![B kísérlet – HPA felskálázás (kubectl)](screenshots/B_test.png)
![B kísérlet – Felskálázott Podok és CPU-terhelés (k9s)](screenshots/B_test_k9s.png)
![B kísérlet – HPA részletes események (kubectl describe hpa)](screenshots/B_test_describe.png)

### C kísérlet – Visszaskálázás

A terhelés csökkentése után a CPU-kihasználtság 50% alá esik, majd a stabilizációs időszak leteltével a HPA visszaállítja a replikaszámot 2-re. (ld. 5. pont alacsony terhelés)

![C kísérlet – HPA visszaskálázás (kubectl)](screenshots/C_test.png)
![C kísérlet – Visszaskálázott Podok (k9s)](screenshots/C_test_k9s.png)
![C kísérlet – HPA visszaskálázási események (kubectl describe hpa)](screenshots/C_test_describe.png)

HPA állapotának vizsgálata:

```bash
kubectl get hpa -n cys05y
kubectl describe hpa python-hpa -n cys05y
```

---

## 8. Hibatűrés

Egy Pod törlésekor (`kubectl delete pod <pod-név> -n cys05y` vagy `k9s` felületen) a tulajdonos ReplicaSet azonnal észleli az eltérést a kívánt replikaszámtól, és automatikusan létrehoz egy csere-Podot. A `python-backend` Service közben folyamatosan az egészséges replikákra irányítja a forgalmat, így az alkalmazás helyreáll. A 7.3. szakasz kérdéseire adott részletes válaszok a [README.txt](README.txt) fájlban is megtalálhatók.

### Python backend Pod törlése és helyreállítása

Az egyik `python-backend` Pod törlése után a ReplicaSet azonnal elindít egy új Podot, a meglévő másik replika és a Service pedig biztosítja a folyamatos elérhetőséget az Nginx frontendről is.

![Python Pod törlésének megerősítése (k9s)](screenshots/delete_python_confirm.png)
![Python Pod törlése után automatikusan újraindított replika (k9s)](screenshots/delete_python_after.png)
![Alkalmazás működésének ellenőrzése Python Pod törlése után](screenshots/delete_python_verify.png)

### Nginx frontend Pod törlése és helyreállítása

Az `nginx-frontend` Pod törlése után a Kubernetes szintén automatikusan újraütemezi a Podot, így a webes felület és a reverse proxy rövid időn belül ismét elérhetővé válik.

![Nginx Pod törlésének megerősítése (k9s)](screenshots/delete_nginx_confirm.png)
![Nginx Pod törlése után automatikusan újraindított Pod (k9s)](screenshots/delete_nginx_after.png)
![Nginx frontend elérhetőségének ellenőrzése törlés után](screenshots/delete_nginx_verify.png)

---

## 9. Helm chart és automatizált telepítés

A Helm chart a `helm/webapp/` könyvtárban található.

### Validálás és renderelés

```bash
helm lint ./helm/webapp
helm template webapp ./helm/webapp --namespace cys05y
```

![Helm chart validálása és renderelése](screenshots/helm_validate_and_render.png)

### Telepítés / frissítés a `deploy.sh` szkripttel

```bash
./deploy.sh
```

![Helm chart telepítése](screenshots/helm_deploy.png)

### Release állapotának megtekintése

```bash
helm list -n cys05y
helm status webapp -n cys05y
helm get values webapp -n cys05y
```

![Helm check 1](screenshots/helm_check1.png)
![Helm check 2](screenshots/helm_check2.png)

### Konfiguráció módosítása és frissítés

A load generator value-inak átállítása után (values.yaml) deployolva (a korábbi 5 helyett most már csak 2 backend pod indul):

![Helm update 1](screenshots/helm_update1.png)
...
![Helm update 2](screenshots/helm_update2.png)

k9s-ből nyitott shellen keresztül is ellenőriztem, hogy az értékek módosultak:
![Helm update 3](screenshots/helm_update3.png)

### Eltávolítás

```bash
helm uninstall webapp -n cys05y
```

A `helm uninstall` eltávolítja a release-hez tartozó összes Kubernetes erőforrást (Deploymentek, Service-ek, HPA, ConfigMapok). A `--create-namespace` opcióval létrehozott `cys05y` névtér megmarad, és a `./deploy.sh` újbóli futtatásával az alkalmazás azonnal újratelepíthető.

![Helm uninstall parancssor](screenshots/helm_uninstall1.png)
![Helm uninstall k9s-bol](screenshots/helm_uninstall2.png)

---

## 10. Teszteredmények és ellenőrzőlista

### 1. Frontend elérése (`/`)
**Elvárt eredmény**: Az Nginx visszaadja a HTML oldalt.

![1. teszt – Frontend elérése](screenshots/1.png)

### 2. `/api/message` hívása
**Elvárt eredmény**: A Python backend visszaadja a JSON üzenetet.

![2. teszt – /api/message](screenshots/2.png)

### 3. `/api/info` többszöri hívása
**Elvárt eredmény**: Különböző backend hostname-ek figyelhetők meg a válaszokban.

![3. teszt – /api/info terheléselosztás](screenshots/3_1.png)
![3. teszt – /api/info terheléselosztás](screenshots/3_2.png)

### 4. `/api/compute` hívása
**Elvárt eredmény**: CPU-intenzív prímszám-számítás fut le és tér vissza eredménnyel.

![4. teszt – /api/compute](screenshots/4.png)

### 5. Backend replikák ellenőrzése
**Elvárt eredmény**: Legalább két Python backend Pod fut.

![5. teszt – Backend replikák](screenshots/5.png)

### 6. Erőforrás-használat megtekintése (`kubectl top`)
**Elvárt eredmény**: A CPU- és memóriametrikák elérhetők (`kubectl top pods -n cys05y`, `kubectl top nodes`).

![6. teszt – Erőforrás-használat](screenshots/6.png)

### 7. Terhelésgenerátor terhelésének növelése
**Elvárt eredmény**: A Python backend CPU-kihasználtsága megemelkedik.
```bash
kubectl apply -f k8s/load-generator-configmap.yaml
kubectl rollout restart deployment/python-load-generator -n cys05y
```

![7. teszt – Megnövekedett CPU-kihasználtság](screenshots/7.png)

### 8-16. a fentiekben megtalálható
