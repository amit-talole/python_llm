
arr = [8,7,6,5,4,3,2,1]



def bubble_sort(arr):
    for i in range(len(arr)):
        print("Pass", i )
        for j in range(len(arr)-i-1):
            print("Comparing", len(arr)-i-1)
            if arr[j] > arr[j+1]:
                arr[j], arr[j+1] = arr[j+1], arr[j]
    return arr


print(bubble_sort(arr))