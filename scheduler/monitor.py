import os


class StorageMonitor:

    def usage(self):

        total = 0

        for file in os.listdir(
            "data/volumes"
        ):

            total += os.path.getsize(
                f"data/volumes/{file}"
            )

        return total