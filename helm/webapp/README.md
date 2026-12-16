# webapp Helm Chart

Helm chart a kétszintű Kubernetes házi feladat alkalmazáshoz (Neptun-kód: `CYS05Y`).

## Telepített erőforrások

- `python-backend` Deployment, ClusterIP Service és `python-hpa` HorizontalPodAutoscaler (`autoscaling/v2`)
- `nginx-frontend` Deployment, NodePort Service és `nginx-config` ConfigMap
- `python-load-generator` Deployment és `load-generator-config` ConfigMap

## Használat

```bash
helm lint ./helm/webapp
helm template webapp ./helm/webapp --namespace cys05y
helm upgrade --install webapp ./helm/webapp --namespace cys05y --create-namespace --force-conflicts
helm status webapp -n cys05y
helm uninstall webapp -n cys05y
```
