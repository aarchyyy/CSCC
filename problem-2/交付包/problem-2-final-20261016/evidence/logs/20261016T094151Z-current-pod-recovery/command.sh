set -eu
actual_user=$(id -un)
[ "$actual_user" = scnuz0kitg ]
kubectl --kubeconfig /work/home/scnuz0kitg/.kube/20078-k8s1/account-1501687613687808-95ca83b5/config --namespace account-1501687613687808-95ca83b5 get pods -o json
