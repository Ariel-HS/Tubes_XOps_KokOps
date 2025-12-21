# Setup Minikube

### Container Registry (Gitlab.Informatika)

1. Install [OpenVPN Connect](https://openvpn.net/client/)

2. Donwload Config and Setup OpenVPN for VPN ITB  
Here: https://spsi.itb.ac.id/docs/panduan-instalasi-vpn 

3. Docker Login 
    ``` bash
    docker login gitlab.informatika.org:4567
    ```

### Setup Minikube

1. Start Minikube
    ``` bash
    minikube start
    ```

2. Build Docker Image
    ``` bash
    docker build -f ./src/frontend/Dockerfile -t gitlab.informatika.org:4567/xops-group-5/kokops/frontend:latest ./src/frontend
    ```

3. Push Image to Registry
    ``` bash
    docker push gitlab.informatika.org:4567/xops-group-5/kokops/frontend
    ```

4. Add Secret Credentials to kubectl (so it can use the registry)
    ``` bash
    kubectl create secret docker-registry gitlab-registry-secret --docker-server=gitlab.informatika.org:4567 --docker-username=<YOUR_GITLAB_USERNAME> --docker-password=<YOUR_GITLAB_ACCESS_TOKEN> --docker-email=<YOUR_EMAIL>
    ```

5. Apply Manifest
    ```bash
    kubectl apply -k src/k8s/
    ```

6. Check pods
   ```
   kubectl get pods
   ```

7. Check services
   ```
   kubectl get svc
   ```

8. Access frontend
   ```
   minikube service frontend

   or 
   
   kubectl port-forward svc/frontend 5173:5173
   ```
   
   This opens the frontend in your browser using Minikube’s tunnel.


## 2. Run After Shutdown

If you already set up everything once, the workflow after a PC restart is:

1. Start Minikube again:

   ```
   minikube start
   ```

2. Recheck services:

   ```
   kubectl get pods
   kubectl get svc
   ```

3. If everything is running, open the frontend:

   ```
   minikube service frontend-service
   ```

4. If pods are in `CrashLoopBackOff` or `ImagePullBackOff`, restart them (see below).

## 3. Useful Commands

### 🔎 Get resources

    ```
    kubectl get pods
    kubectl get svc
    kubectl get deployments
    kubectl get pvc
    ```

### 📜 Logs

    ```
    kubectl logs <pod-name>
    ```

    ```
    kubectl describe pod <pod-name>
    ```

### 🔄 Restart

- Restart a deployment:

  ```
  kubectl rollout restart deployment <deployment-name>
  ```

- Restart a pod (delete and let deployment recreate):
  ```
  kubectl delete pod <pod-name>
  ```

### 🗑 Delete

- Delete all in current namespace:

  ```
  kubectl delete all --all
  ```

- Delete one deployment:

  ```
  kubectl delete deployment <deployment-name>
  ```

- Delete Minikube cluster completely:
  ```
  minikube delete
  ```

### 🚀 Re-apply manifests

    ```
    kubectl apply -k k8s/
    ```

## Notes

- Postgres and Redis have **PVCs** (persistent storage). If you want to reset them fully, also delete PVCs:

  ```
  kubectl delete pvc --all
  ```

- If `kubectl` warns about version mismatch with Kubernetes, use:

  ```
  minikube kubectl -- get pods -A
  ```